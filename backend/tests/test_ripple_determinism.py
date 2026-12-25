from __future__ import annotations

import json

import pytest
from sqlalchemy.orm import sessionmaker

from app.context.events import append_event
from app.context.snapshot import build_snapshot
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods
from app.db.session import _make_engine, init_db
from app.planner.ripple import plan_day


@pytest.fixture()
def db_session(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'rip.db').as_posix()}")
    init_db(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with Session() as db:
        seed_foods(db)
        seed_exercises(db)
        ensure_demo_user(db, with_history=True)
        yield db
    engine.dispose()


def test_ripple_determinism_identical_snapshot_same_plan(db_session):
    snap = build_snapshot(db_session, DEMO_USER_ID)
    r1 = plan_day(db_session, snap)
    r2 = plan_day(db_session, snap)
    assert json.dumps(r1["plan"], sort_keys=True) == json.dumps(r2["plan"], sort_keys=True)
    assert r1["plan"]["snapshot_hash"] == r2["plan"]["snapshot_hash"]
    # Initial plan (no previous diff) must still generate a rich spoken summary
    summary = r1["plan"]["tamil_summary"]
    assert "Workout" in summary and "minutes" in summary
    assert "Dinner" in summary and "rupees" in summary


def test_cross_domain_recovery_and_constraint_ripple(db_session):
    # Baseline plan
    base_snap = build_snapshot(db_session, DEMO_USER_ID)
    base_res = plan_day(db_session, base_snap)

    # Single update: 5h sleep, legs sore, 30 min, ₹70 dinner
    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="readiness_reported",
        payload={"sleep_hours": 5.0, "soreness": [{"region": "legs", "level": 3}], "pain": []},
    )
    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="constraint_set",
        payload={"type": "time_min", "value": 30, "scope": "today", "applies_to": "workout"},
    )
    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="constraint_set",
        payload={"type": "budget_inr", "value": 70, "scope": "today", "applies_to": "dinner"},
    )
    db_session.commit()

    new_snap = build_snapshot(db_session, DEMO_USER_ID)
    new_res = plan_day(db_session, new_snap, previous_plan=base_res["plan"])

    assert new_res["plan"]["readiness"]["level"] == "amber"
    assert new_res["plan"]["workout"]["estimated_min"] <= 30.0
    assert new_res["plan"]["dinner"]["approx_price_inr"] <= 70.0
    fired = {t["rule_id"] for t in new_res["trace"]}
    assert {"R1", "R2", "R4"}.issubset(fired)
    assert new_res["diff"]["has_previous"] is True
    assert new_res["diff"]["workout_duration_min"]["to"] <= 30.0


def test_constraint_scope_precedence_today_beats_later_standing(db_session):
    from datetime import datetime, timedelta, timezone

    from app.context.events import to_local_date

    now = datetime.now(timezone.utc)
    ist = timezone(timedelta(hours=5, minutes=30))
    today_ist = to_local_date(now)
    t_early = datetime(today_ist.year, today_ist.month, today_ist.day, 0, 1, 0, tzinfo=ist)
    t_late = t_early + timedelta(minutes=30)
    t_yesterday = now - timedelta(days=1)

    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="constraint_set",
        payload={"type": "time_min", "value": 30, "scope": "today", "applies_to": "workout"},
        occurred_at=t_early.isoformat(),
    )
    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="constraint_set",
        payload={"type": "time_min", "value": 90, "scope": "standing", "applies_to": "workout"},
        occurred_at=t_late.isoformat(),
    )
    # Yesterday's 'today' override MUST expire and NOT win over standing/today
    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="constraint_set",
        payload={"type": "budget_inr", "value": 40, "scope": "today", "applies_to": "dinner"},
        occurred_at=t_yesterday.isoformat(),
    )
    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="workout_logged",
        payload={"muscle": "chest", "when": "yesterday"},
        occurred_at=t_yesterday.isoformat(),
    )
    db_session.commit()

    snap = build_snapshot(db_session, DEMO_USER_ID)
    assert snap.constraints.time_min == 30
    assert snap.provenance["time_min"].endswith(":today")
    assert snap.constraints.budget_inr == 120.0  # yesterday's ₹40 expired
    assert "chest" in snap.recent_muscles


def test_recent_muscles_expires_after_72_hours(db_session):
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    recent_ts = (now - timedelta(hours=24)).isoformat()
    stale_ts = (now - timedelta(days=10)).isoformat()
    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="workout_logged",
        payload={"muscle": "chest", "when": "yesterday"},
        occurred_at=recent_ts,
    )
    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="workout_logged",
        payload={"muscle": "legs", "when": "last week"},
        occurred_at=stale_ts,
    )
    db_session.commit()

    snap = build_snapshot(db_session, DEMO_USER_ID)
    assert "chest" in snap.recent_muscles
    assert "legs" not in snap.recent_muscles
