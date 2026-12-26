from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Event

IST = timezone(timedelta(hours=5, minutes=30))


def to_local_date(dt_or_iso: datetime | str) -> date:
    """Convert a datetime or ISO-8601 string to the calendar date in IST (+05:30)."""
    if isinstance(dt_or_iso, datetime):
        dt = dt_or_iso
    else:
        dt = datetime.fromisoformat(dt_or_iso.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST).date()

VALID_EVENT_TYPES = {
    "meal_logged",
    "workout_logged",
    "readiness_reported",
    "constraint_set",
    "feedback_given",
    "safety_flag_raised",
    "safety_flag_cleared",
}


def append_event(
    db: Session,
    *,
    user_id: str,
    event_type: str,
    payload: dict[str, Any],
    provenance: str = "user_stated",
    occurred_at: str | None = None,
) -> Event:
    if event_type not in VALID_EVENT_TYPES:
        raise ValueError(f"Unsupported event_type: {event_type}")
    now_iso = datetime.now(timezone.utc).isoformat()
    if occurred_at is not None:
        try:
            dt = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            normalized_occurred_at = dt.astimezone(timezone.utc).isoformat()
        except ValueError as exc:
            raise ValueError(f"Invalid occurred_at ISO-8601 timestamp: {occurred_at}") from exc
    else:
        normalized_occurred_at = now_iso
    ev = Event(
        id=f"ev_{uuid.uuid4().hex[:16]}",
        user_id=user_id,
        event_type=event_type,
        payload_json=json.dumps(payload, ensure_ascii=False),
        provenance=provenance,
        occurred_at=normalized_occurred_at,
        created_at=now_iso,
    )
    db.add(ev)
    db.flush()
    return ev


def list_user_events(db: Session, user_id: str, limit: int = 50) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Event)
        .where(Event.user_id == user_id)
        .order_by(Event.occurred_at.desc(), Event.created_at.desc(), Event.id.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": r.id,
            "event_type": r.event_type,
            "payload": json.loads(r.payload_json),
            "provenance": r.provenance,
            "occurred_at": r.occurred_at,
        }
        for r in rows
    ]
