from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

from app.context.events import append_event
from app.context.snapshot import build_snapshot
from app.db.models import Profile, User
from app.db.seed import seed_exercises, seed_foods
from app.db.session import SessionLocal, init_db
from app.exercise.planner import next_rotation_slot
from app.planner.ripple import plan_day


def _create_user(db) -> str:
    uid = f"rot_{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()
    db.add(User(id=uid, label="Rot Tester", is_synthetic=False, created_at=now))
    db.flush()
    db.add(
        Profile(
            user_id=uid,
            goal="muscle_gain",
            diet_type="eggetarian",
            allergens_json="[]",
            experience_level="beginner",
            preferred_language="en-IN",
            standing_constraints_json='{"time_min": 40, "dinner_budget_inr": 70, "gym_ok": true, "equipment": ["gym_full"]}',
        )
    )
    db.commit()
    return uid


def test_fresh_user_starts_on_day_a():
    init_db()
    with SessionLocal() as db:
        uid = _create_user(db)
        rot = next_rotation_slot(db, uid, today=date(2026, 12, 27))
        assert rot["slot"] == "A"
        assert rot["label"] == "Day A"
        assert rot["last_slot"] is None
        assert rot["missed_day"] is False


def test_rotation_cycles_a_b_c_a():
    init_db()
    with SessionLocal() as db:
        uid = _create_user(db)
        base = date(2026, 12, 20)

        # Log Day A -> next should be B
        append_event(
            db,
            user_id=uid,
            event_type="workout_logged",
            payload={"exercise_id": "bb_bench", "rotation_slot": "A", "completed": True},
            provenance="user_stated",
            occurred_at=f"{base.isoformat()}T12:00:00+00:00",
        )
        db.commit()
        assert next_rotation_slot(db, uid, today=base + timedelta(days=1))["slot"] == "B"

        # Log Day B -> next should be C
        append_event(
            db,
            user_id=uid,
            event_type="workout_logged",
            payload={"exercise_id": "bb_squat", "rotation_slot": "B", "completed": True},
            provenance="user_stated",
            occurred_at=f"{(base + timedelta(days=1)).isoformat()}T12:00:00+00:00",
        )
        db.commit()
        assert next_rotation_slot(db, uid, today=base + timedelta(days=2))["slot"] == "C"

        # Log Day C -> wraps cleanly to A
        append_event(
            db,
            user_id=uid,
            event_type="workout_logged",
            payload={"exercise_id": "bb_rdl", "rotation_slot": "C", "completed": True},
            provenance="user_stated",
            occurred_at=f"{(base + timedelta(days=2)).isoformat()}T12:00:00+00:00",
        )
        db.commit()
        rot = next_rotation_slot(db, uid, today=base + timedelta(days=3))
        assert rot["slot"] == "A"
        assert rot["label"] == "Day A"
        assert rot["missed_day"] is False


def test_skipping_days_never_resets_or_adds_makeup_volume():
    init_db()
    with SessionLocal() as db:
        seed_foods(db)
        seed_exercises(db)
        uid = _create_user(db)
        d0 = date(2026, 12, 20)

        # Completed Day A 5 days ago
        append_event(
            db,
            user_id=uid,
            event_type="workout_logged",
            payload={"exercise_id": "bb_bench", "rotation_slot": "A", "completed": True},
            provenance="user_stated",
            occurred_at=f"{d0.isoformat()}T12:00:00+00:00",
        )
        db.commit()

        # 5 days later: should resume on Day B (NOT reset to A), with missed_day=True note
        rot = next_rotation_slot(db, uid, today=d0 + timedelta(days=5))
        assert rot["slot"] == "B"
        assert rot["missed_day"] is True
        assert "No make-up sets" in rot["note"]

        # Compare workout volume with missed_workout=True vs False -> zero makeup sets added
        snap = build_snapshot(db, uid)
        normal = plan_day(db, snap, missed_workout=False)["plan"]["workout"]
        missed = plan_day(db, snap, missed_workout=True)["plan"]["workout"]
        assert len(missed["items"]) == len(normal["items"])
        assert sum(int(i["sets"]) for i in missed["items"]) == sum(int(i["sets"]) for i in normal["items"])


def test_cached_plan_without_rotation_backfills_on_get_plan_today():
    import json
    from fastapi.testclient import TestClient
    from app.db.models import Plan
    from app.main import app

    init_db()
    client = TestClient(app)
    uname = f"rot_cache_{uuid.uuid4().hex[:8]}"
    reg = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "TestPassword!123",
            "label": "Cached Plan User",
            "goal": "muscle_gain",
            "diet_type": "eggetarian",
            "allergens": [],
            "experience_level": "beginner",
            "preferred_language": "en-IN",
            "consent_sarvam": False,
        },
    )
    assert reg.status_code == 200, reg.text
    uid = reg.json()["user_id"]
    headers = {"X-User-Id": uid, "Authorization": f"Bearer {reg.json()['session_token']}"}

    # Strip rotation keys from the persisted Plan.plan_json to simulate an older cached plan
    with SessionLocal() as db:
        row = db.query(Plan).filter(Plan.user_id == uid).order_by(Plan.created_at.desc()).first()
        assert row is not None
        legacy_plan = json.loads(row.plan_json)
        legacy_plan.get("workout", {}).pop("rotation", None)
        legacy_plan.get("workout", {}).pop("rotation_slot", None)
        row.plan_json = json.dumps(legacy_plan)
        db.commit()

    # GET /api/plan/today must backfill rotation metadata cleanly
    res = client.get("/api/plan/today", headers=headers)
    assert res.status_code == 200, res.text
    wk = res.json()["plan"]["workout"]
    assert "rotation" in wk and wk["rotation"] is not None
    assert wk["rotation"]["slot"] in {"A", "B", "C"}
    assert wk["rotation"]["label"] == f"Day {wk['rotation']['slot']}"
    assert isinstance(wk["rotation"]["note"], str) and wk["rotation"]["note"]
    assert isinstance(wk["rotation"]["missed_day"], bool)
    assert wk["rotation_slot"] == wk["rotation"]["slot"]

    # POST /api/plan/simulate must also backfill current_plan.workout.rotation
    sim = client.post("/api/plan/simulate", headers=headers, json={"time_min": 30})
    assert sim.status_code == 200, sim.text
    sim_curr_wk = sim.json()["current_plan"]["workout"]
    assert sim_curr_wk["rotation"]["slot"] == wk["rotation"]["slot"]
