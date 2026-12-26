from __future__ import annotations

import json
import math
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.context.events import to_local_date
from app.context.snapshot import DEFAULT_DINNER_BUDGET_INR, DEFAULT_GYM_OK, DEFAULT_TIME_MIN
from app.db.models import Event, Profile

PROMOTION_WINDOW = timedelta(days=14)
PROMOTION_THRESHOLD = 3


def _promo_key(ctype: str, value: Any) -> str:
    if isinstance(value, bool):
        return f"{ctype}:{str(value).lower()}"
    if isinstance(value, float) and value.is_integer():
        return f"{ctype}:{int(value)}"
    return f"{ctype}:{value}"


def _format_label(ctype: str, value: Any) -> str:
    if ctype == "time_min":
        return f"{int(value)} min workout"
    if ctype == "budget_inr":
        return f"₹{int(round(float(value)))} dinner budget"
    if ctype == "gym_ok":
        return "Gym open" if bool(value) else "Home workouts (gym closed)"
    return f"{ctype}={value}"


def _current_standing_value(standing: dict[str, Any], ctype: str) -> Any:
    if ctype == "time_min":
        return int(standing.get("time_min", DEFAULT_TIME_MIN))
    if ctype == "budget_inr":
        return float(standing.get("dinner_budget_inr", DEFAULT_DINNER_BUDGET_INR))
    if ctype == "gym_ok":
        return bool(standing.get("gym_ok", DEFAULT_GYM_OK))
    return None


def detect_standing_promotions(db: Session, user_id: str) -> list[dict[str, Any]]:
    """Detect repeated temporary 'today' overrides (>=3 in 14d) worth promoting to standing defaults."""
    profile = db.get(Profile, user_id)
    if profile is None:
        return []

    standing = json.loads(profile.standing_constraints_json or "{}")
    dismissed = set(standing.get("dismissed_promotions") or [])
    cutoff = datetime.now(timezone.utc) - PROMOTION_WINDOW
    cutoff_iso = cutoff.isoformat()

    events = db.scalars(
        select(Event)
        .where(
            Event.user_id == user_id,
            Event.event_type == "constraint_set",
            Event.occurred_at >= cutoff_iso,
        )
        .order_by(Event.occurred_at.desc())
    ).all()

    seen_days: set[tuple[str, Any, str]] = set()
    counts: Counter[tuple[str, Any]] = Counter()
    for ev in events:
        try:
            dt = datetime.fromisoformat(ev.occurred_at.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if dt < cutoff:
                continue
            local_day = to_local_date(dt).isoformat()
        except ValueError:
            continue

        payload = json.loads(ev.payload_json or "{}")
        scope = str(payload.get("scope") or "today")
        if scope != "today":
            continue
        ctype = str(payload.get("type") or "")
        val = payload.get("value")
        normalized_val: Any = None
        if (
            ctype == "time_min"
            and not isinstance(val, bool)
            and isinstance(val, (int, float))
            and math.isfinite(val)
            and float(val).is_integer()
            and int(val) > 0
        ):
            normalized_val = int(val)
        elif (
            ctype == "budget_inr"
            and not isinstance(val, bool)
            and isinstance(val, (int, float))
            and math.isfinite(val)
            and float(val) >= 0.0
        ):
            normalized_val = float(val)
        elif ctype == "gym_ok" and isinstance(val, bool):
            normalized_val = val
        if normalized_val is None:
            continue
        day_key = (ctype, normalized_val, local_day)
        if day_key in seen_days:
            continue
        seen_days.add(day_key)
        counts[(ctype, normalized_val)] += 1

    proposals: list[dict[str, Any]] = []
    sorted_counts = sorted(counts.items(), key=lambda item: (-item[1], item[0][0], str(item[0][1])))
    for (ctype, val), cnt in sorted_counts:
        if cnt < PROMOTION_THRESHOLD:
            continue
        cur = _current_standing_value(standing, ctype)
        if cur == val:
            continue
        key = _promo_key(ctype, val)
        if key in dismissed:
            continue
        label = _format_label(ctype, val)
        proposals.append(
            {
                "key": key,
                "type": ctype,
                "value": val,
                "count": cnt,
                "label": label,
                "message": f"You used {label} {cnt} times in the last 14 days — make it your default?",
            }
        )
    return proposals
