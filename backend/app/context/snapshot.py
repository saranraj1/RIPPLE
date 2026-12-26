from __future__ import annotations

import hashlib
import json
import math
from datetime import date, datetime, timedelta, timezone
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.context.events import to_local_date
from app.db.models import Event, Profile


DEFAULT_TIME_MIN = 60
DEFAULT_DINNER_BUDGET_INR = 120.0
DEFAULT_GYM_OK = True
DEFAULT_EQUIPMENT = ["gym_full", "dumbbells", "bodyweight"]


class EffectiveConstraints(BaseModel):
    time_min: int = DEFAULT_TIME_MIN
    budget_inr: float = DEFAULT_DINNER_BUDGET_INR
    gym_ok: bool = DEFAULT_GYM_OK
    equipment: list[str] = Field(default_factory=lambda: list(DEFAULT_EQUIPMENT))


class ReadinessSnapshot(BaseModel):
    sleep_hours: float | None = None
    fatigue: int | None = None
    soreness: list[dict[str, Any]] = Field(default_factory=list)
    pain: list[dict[str, Any]] = Field(default_factory=list)


class ContextSnapshot(BaseModel):
    as_of: str
    rules_version: str = "1.0.0"
    user_id: str
    goal: str
    diet_type: str
    allergens: list[str]
    experience_level: str
    constraints: EffectiveConstraints
    readiness: ReadinessSnapshot
    event_count: int
    recent_muscles: list[str] = Field(default_factory=list)
    preferred_exercises: list[str] = Field(default_factory=list)
    provenance: dict[str, str]
    snapshot_hash: str


SCOPE_PRIORITY = {"default": 0, "inferred": 1, "standing": 2, "this_week": 3, "today": 4}
RECENT_MUSCLE_WINDOW = timedelta(hours=72)


def _is_within_recent_window(occurred_at: str, now_utc: datetime) -> bool:
    try:
        dt = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = now_utc - dt
        return timedelta(0) <= delta <= RECENT_MUSCLE_WINDOW
    except ValueError:
        return False


def _is_today_ist(occurred_at: str, today_iso: str) -> bool:
    try:
        return to_local_date(occurred_at).isoformat() == today_iso
    except ValueError:
        return False


def _is_within_this_week_ist(occurred_at: str, today_iso: str) -> bool:
    try:
        ev_date = to_local_date(occurred_at)
        today = date.fromisoformat(today_iso)
        return 0 <= (today - ev_date).days <= 6
    except ValueError:
        return False


def _parse_finite_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (ValueError, TypeError, OverflowError):
        return None
    return f if math.isfinite(f) else None


def _parse_positive_int(val: Any) -> int | None:
    f = _parse_finite_float(val)
    if f is None or not f.is_integer() or int(f) <= 0:
        return None
    return int(f)


def _parse_nonneg_float(val: Any) -> float | None:
    f = _parse_finite_float(val)
    if f is None or f < 0.0:
        return None
    return f


def _canonical_sort_dicts(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(items, key=lambda x: json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False))


def _compute_hash(payload: dict[str, Any]) -> str:
    # Exclude wall-clock noise and event_count so identical effective state always hashes identically
    clean = {k: v for k, v in payload.items() if k not in {"as_of", "snapshot_hash", "event_count"}}
    canonical = json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_snapshot(db: Session, user_id: str) -> ContextSnapshot:
    profile = db.get(Profile, user_id)
    if profile is None:
        raise ValueError(f"Profile not found for user_id={user_id}")

    standing_raw = json.loads(profile.standing_constraints_json or "{}")
    standing = standing_raw if isinstance(standing_raw, dict) else {}
    standing_time = _parse_positive_int(standing.get("time_min"))
    standing_budget = _parse_nonneg_float(standing.get("dinner_budget_inr"))
    standing_gym_ok = standing.get("gym_ok") if isinstance(standing.get("gym_ok"), bool) else None
    raw_eq = standing.get("equipment")
    constraints = EffectiveConstraints(
        time_min=standing_time if standing_time is not None else DEFAULT_TIME_MIN,
        budget_inr=standing_budget if standing_budget is not None else DEFAULT_DINNER_BUDGET_INR,
        gym_ok=standing_gym_ok if standing_gym_ok is not None else DEFAULT_GYM_OK,
        equipment=list(raw_eq) if isinstance(raw_eq, list) else list(DEFAULT_EQUIPMENT),
    )
    equipment_priority = SCOPE_PRIORITY["standing"] if isinstance(raw_eq, list) else SCOPE_PRIORITY["default"]
    provenance: dict[str, str] = {
        "time_min": "default",
        "budget_inr": "default",
        "gym_ok": "default",
        "equipment": "default",
        "readiness": "default",
    }
    readiness = ReadinessSnapshot()

    # Track effective constraint values per scope so strict precedence holds:
    # today (4) > this_week (3) > standing (2) > inferred (1) > default (0)
    scoped_values: dict[str, dict[str, tuple[Any, str]]] = {
        "time_min": {},
        "budget_inr": {},
        "gym_ok": {},
    }
    # Seed explicit profile standing values at scope="standing" so inferred events cannot override them
    if standing_time is not None:
        scoped_values["time_min"]["standing"] = (standing_time, "standing")
        provenance["time_min"] = "standing"
    if standing_budget is not None:
        scoped_values["budget_inr"]["standing"] = (standing_budget, "standing")
        provenance["budget_inr"] = "standing"
    if standing_gym_ok is not None:
        scoped_values["gym_ok"]["standing"] = (standing_gym_ok, "standing")
        provenance["gym_ok"] = "standing"
    recent_muscles: list[str] = []
    safety_flags: dict[str, dict[str, Any]] = {}
    now_utc = datetime.now(timezone.utc)
    today_iso = to_local_date(now_utc).isoformat()

    events = db.scalars(
        select(Event)
        .where(Event.user_id == user_id)
        .order_by(Event.occurred_at.asc(), Event.created_at.asc(), Event.id.asc())
    ).all()

    for ev in events:
        payload_raw = json.loads(ev.payload_json or "{}")
        payload = payload_raw if isinstance(payload_raw, dict) else {}
        if ev.event_type == "constraint_set":
            ctype = payload.get("type")
            val = payload.get("value")
            scope = str(payload.get("scope") or "today")
            if scope not in SCOPE_PRIORITY:
                scope = "today"
            # Expire yesterday's/older 'today' overrides so they don't stick forever
            if scope == "today" and not _is_today_ist(ev.occurred_at, today_iso):
                continue
            if scope == "this_week" and not _is_within_this_week_ist(ev.occurred_at, today_iso):
                continue
            if ctype == "time_min":
                parsed_time = _parse_positive_int(val)
                if parsed_time is not None:
                    scoped_values["time_min"][scope] = (parsed_time, ev.provenance)
            elif ctype == "budget_inr":
                parsed_budget = _parse_nonneg_float(val)
                if parsed_budget is not None:
                    scoped_values["budget_inr"][scope] = (parsed_budget, ev.provenance)
            elif ctype == "gym_ok" and isinstance(val, bool):
                scoped_values["gym_ok"][scope] = (val, ev.provenance)
            elif ctype == "equipment" and isinstance(val, str) and val.strip():
                eq_val = val.strip()
                scope_prio = SCOPE_PRIORITY[scope]
                if eq_val not in constraints.equipment:
                    constraints.equipment.append(eq_val)
                if scope_prio >= equipment_priority:
                    equipment_priority = scope_prio
                    provenance["equipment"] = ev.provenance
        elif ev.event_type == "workout_logged":
            muscle = payload.get("muscle")
            if (
                isinstance(muscle, str)
                and muscle.strip()
                and _is_within_recent_window(ev.occurred_at, now_utc)
            ):
                m_norm = muscle.strip().lower()
                if m_norm not in recent_muscles:
                    recent_muscles.append(m_norm)
        elif ev.event_type == "readiness_reported":
            if payload.get("sleep_hours") is not None:
                parsed_sleep = _parse_finite_float(payload["sleep_hours"])
                if parsed_sleep is not None:
                    readiness.sleep_hours = parsed_sleep
            if payload.get("fatigue") is not None:
                fatigue_val = _parse_finite_float(payload["fatigue"])
                if fatigue_val is not None:
                    readiness.fatigue = int(fatigue_val)
            if "soreness" in payload and payload["soreness"] is not None:
                raw_sore = payload["soreness"]
                if isinstance(raw_sore, list):
                    parsed_sore = [item for item in raw_sore if isinstance(item, dict)]
                    if not raw_sore or parsed_sore:
                        readiness.soreness = parsed_sore
            if "pain" in payload and payload["pain"] is not None:
                raw_pain = payload["pain"]
                if isinstance(raw_pain, list):
                    parsed_pain = [item for item in raw_pain if isinstance(item, dict)]
                    if not raw_pain or parsed_pain:
                        readiness.pain = parsed_pain
            provenance["readiness"] = ev.provenance
        elif ev.event_type == "safety_flag_raised":
            raw_region = payload.get("region")
            region_str = str(raw_region).strip() if raw_region is not None else ""
            region = region_str.lower() if region_str else "joint"
            safety_flags[region] = {"region": region_str if region_str else "joint"}
            provenance["safety"] = ev.provenance
        elif ev.event_type == "safety_flag_cleared":
            if payload.get("clear_all"):
                safety_flags.clear()
                readiness.pain = []
            else:
                region = str(payload.get("region") or "").strip().lower()
                if region:
                    safety_flags.pop(region, None)
                    readiness.pain = [
                        p for p in readiness.pain if str(p.get("region") or "").strip().lower() != region
                    ]
            provenance["safety"] = ev.provenance

    # Merge persistent safety flags so later readiness_reported events never erase them
    existing_regions = {str(p.get("region") or "").strip().lower() for p in readiness.pain}
    for region_key, flag_entry in safety_flags.items():
        if region_key not in existing_regions:
            readiness.pain.append(flag_entry)
            existing_regions.add(region_key)

    # Canonical ordering for deterministic snapshot hashing
    constraints.equipment = sorted({str(x) for x in constraints.equipment if str(x).strip()})
    readiness.soreness = _canonical_sort_dicts(readiness.soreness)
    readiness.pain = _canonical_sort_dicts(readiness.pain)

    # Resolve highest-precedence scope for each constraint
    for ctype in ("time_min", "budget_inr", "gym_ok"):
        entries = scoped_values[ctype]
        if entries:
            winner_scope = max(entries.keys(), key=lambda s: SCOPE_PRIORITY[s])
            win_val, win_prov = entries[winner_scope]
            setattr(constraints, ctype, win_val)
            provenance[ctype] = f"{win_prov}:{winner_scope}"

    raw_allergens = json.loads(profile.allergens_json or "[]")
    allergens_list = raw_allergens if isinstance(raw_allergens, list) else []
    raw_pref = standing.get("preferred_exercises")
    pref_list = raw_pref if isinstance(raw_pref, list) else []
    base_dict: dict[str, Any] = {
        "as_of": datetime.now(timezone.utc).isoformat(),
        "rules_version": "1.0.0",
        "user_id": user_id,
        "goal": profile.goal,
        "diet_type": profile.diet_type,
        "allergens": sorted({str(x) for x in allergens_list if str(x).strip()}),
        "experience_level": profile.experience_level,
        "constraints": constraints.model_dump(),
        "readiness": readiness.model_dump(),
        "event_count": len(events),
        "recent_muscles": sorted(set(recent_muscles)),
        "preferred_exercises": sorted(
            {str(x) for x in pref_list if isinstance(x, str) and x.strip()}
        ),
        "provenance": provenance,
        "snapshot_hash": "",
    }
    base_dict["snapshot_hash"] = _compute_hash(base_dict)
    return ContextSnapshot(**base_dict)
