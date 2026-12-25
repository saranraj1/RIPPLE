from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Event, Profile


class EffectiveConstraints(BaseModel):
    time_min: int = 60
    budget_inr: float = 120.0
    gym_ok: bool = True
    equipment: list[str] = Field(default_factory=lambda: ["gym_full", "dumbbells", "bodyweight"])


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
    provenance: dict[str, str]
    snapshot_hash: str


def _compute_hash(payload: dict[str, Any]) -> str:
    # Exclude wall-clock noise so identical state always hashes identically
    clean = {k: v for k, v in payload.items() if k not in {"as_of", "snapshot_hash"}}
    canonical = json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_snapshot(db: Session, user_id: str) -> ContextSnapshot:
    profile = db.get(Profile, user_id)
    if profile is None:
        raise ValueError(f"Profile not found for user_id={user_id}")

    standing = json.loads(profile.standing_constraints_json or "{}")
    constraints = EffectiveConstraints(
        time_min=int(standing.get("time_min", 60)),
        budget_inr=float(standing.get("dinner_budget_inr", 120.0)),
        gym_ok=bool(standing.get("gym_ok", True)),
        equipment=list(standing.get("equipment", ["gym_full", "dumbbells", "bodyweight"])),
    )
    provenance: dict[str, str] = {
        "time_min": "default",
        "budget_inr": "default",
        "gym_ok": "default",
        "equipment": "default",
        "readiness": "default",
    }
    readiness = ReadinessSnapshot()

    events = db.scalars(
        select(Event)
        .where(Event.user_id == user_id)
        .order_by(Event.occurred_at.asc(), Event.created_at.asc())
    ).all()

    # Apply event stream in chronological order (latest explicit override wins in v0)
    for ev in events:
        payload = json.loads(ev.payload_json)
        if ev.event_type == "constraint_set":
            ctype = payload.get("type")
            val = payload.get("value")
            if ctype == "time_min" and isinstance(val, (int, float)):
                constraints.time_min = int(val)
                provenance["time_min"] = ev.provenance
            elif ctype == "budget_inr" and isinstance(val, (int, float)):
                constraints.budget_inr = float(val)
                provenance["budget_inr"] = ev.provenance
            elif ctype == "gym_ok" and isinstance(val, bool):
                constraints.gym_ok = val
                provenance["gym_ok"] = ev.provenance
            elif ctype == "equipment" and isinstance(val, str):
                if val not in constraints.equipment:
                    constraints.equipment.append(val)
                provenance["equipment"] = ev.provenance
        elif ev.event_type == "readiness_reported":
            if payload.get("sleep_hours") is not None:
                readiness.sleep_hours = float(payload["sleep_hours"])
            if payload.get("fatigue") is not None:
                readiness.fatigue = int(payload["fatigue"])
            if payload.get("soreness"):
                readiness.soreness = list(payload["soreness"])
            if payload.get("pain"):
                readiness.pain = list(payload["pain"])
            provenance["readiness"] = ev.provenance
        elif ev.event_type == "safety_flag_raised":
            region = payload.get("region")
            if region and not any(p.get("region") == region for p in readiness.pain):
                readiness.pain.append({"region": region})
            provenance["safety"] = ev.provenance

    base_dict: dict[str, Any] = {
        "as_of": datetime.now(timezone.utc).isoformat(),
        "rules_version": "1.0.0",
        "user_id": user_id,
        "goal": profile.goal,
        "diet_type": profile.diet_type,
        "allergens": json.loads(profile.allergens_json or "[]"),
        "experience_level": profile.experience_level,
        "constraints": constraints.model_dump(),
        "readiness": readiness.model_dump(),
        "event_count": len(events),
        "provenance": provenance,
        "snapshot_hash": "",
    }
    base_dict["snapshot_hash"] = _compute_hash(base_dict)
    return ContextSnapshot(**base_dict)
