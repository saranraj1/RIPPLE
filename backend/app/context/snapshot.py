from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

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


def _is_today_utc(occurred_at: str, today_iso: str) -> bool:
    try:
        dt = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).date().isoformat() == today_iso
    except ValueError:
        return False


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

    standing = json.loads(profile.standing_constraints_json or "{}")
    constraints = EffectiveConstraints(
        time_min=int(standing.get("time_min", DEFAULT_TIME_MIN)),
        budget_inr=float(standing.get("dinner_budget_inr", DEFAULT_DINNER_BUDGET_INR)),
        gym_ok=bool(standing.get("gym_ok", DEFAULT_GYM_OK)),
        equipment=list(standing.get("equipment", DEFAULT_EQUIPMENT)),
    )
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
    if "time_min" in standing and standing["time_min"] is not None:
        scoped_values["time_min"]["standing"] = (int(standing["time_min"]), "standing")
        provenance["time_min"] = "standing"
    if "dinner_budget_inr" in standing and standing["dinner_budget_inr"] is not None:
        scoped_values["budget_inr"]["standing"] = (float(standing["dinner_budget_inr"]), "standing")
        provenance["budget_inr"] = "standing"
    if "gym_ok" in standing and standing["gym_ok"] is not None:
        scoped_values["gym_ok"]["standing"] = (bool(standing["gym_ok"]), "standing")
        provenance["gym_ok"] = "standing"
    recent_muscles: list[str] = []
    safety_flags: dict[str, dict[str, Any]] = {}
    now_utc = datetime.now(timezone.utc)
    today_iso = now_utc.date().isoformat()

    events = db.scalars(
        select(Event)
        .where(Event.user_id == user_id)
        .order_by(Event.occurred_at.asc(), Event.created_at.asc())
    ).all()

    for ev in events:
        payload = json.loads(ev.payload_json)
        if ev.event_type == "constraint_set":
            ctype = payload.get("type")
            val = payload.get("value")
            scope = str(payload.get("scope") or "today")
            if scope not in SCOPE_PRIORITY:
                scope = "today"
            # Expire yesterday's/older 'today' overrides so they don't stick forever
            if scope == "today" and not _is_today_utc(ev.occurred_at, today_iso):
                continue
            if (
                ctype == "time_min"
                and not isinstance(val, bool)
                and isinstance(val, (int, float))
                and math.isfinite(float(val))
                and int(val) > 0
            ):
                scoped_values["time_min"][scope] = (int(val), ev.provenance)
            elif (
                ctype == "budget_inr"
                and not isinstance(val, bool)
                and isinstance(val, (int, float))
                and math.isfinite(float(val))
                and float(val) >= 0.0
            ):
                scoped_values["budget_inr"][scope] = (float(val), ev.provenance)
            elif ctype == "gym_ok" and isinstance(val, bool):
                scoped_values["gym_ok"][scope] = (val, ev.provenance)
            elif ctype == "equipment" and isinstance(val, str):
                if val not in constraints.equipment:
                    constraints.equipment.append(val)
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
                readiness.sleep_hours = float(payload["sleep_hours"])
            if payload.get("fatigue") is not None:
                readiness.fatigue = int(payload["fatigue"])
            if "soreness" in payload and payload["soreness"] is not None:
                readiness.soreness = list(payload["soreness"])
            if "pain" in payload and payload["pain"] is not None:
                readiness.pain = list(payload["pain"])
            provenance["readiness"] = ev.provenance
        elif ev.event_type == "safety_flag_raised":
            region = str(payload.get("region") or "").strip().lower()
            if region:
                safety_flags[region] = {"region": payload.get("region", region)}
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

    base_dict: dict[str, Any] = {
        "as_of": datetime.now(timezone.utc).isoformat(),
        "rules_version": "1.0.0",
        "user_id": user_id,
        "goal": profile.goal,
        "diet_type": profile.diet_type,
        "allergens": sorted({str(x) for x in json.loads(profile.allergens_json or "[]") if str(x).strip()}),
        "experience_level": profile.experience_level,
        "constraints": constraints.model_dump(),
        "readiness": readiness.model_dump(),
        "event_count": len(events),
        "recent_muscles": sorted(set(recent_muscles)),
        "preferred_exercises": sorted(
            {str(x) for x in standing.get("preferred_exercises", []) if isinstance(x, str) and x.strip()}
        ),
        "provenance": provenance,
        "snapshot_hash": "",
    }
    base_dict["snapshot_hash"] = _compute_hash(base_dict)
    return ContextSnapshot(**base_dict)
