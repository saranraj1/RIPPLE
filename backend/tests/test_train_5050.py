from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models import Event
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_synthetic_arun_history
from app.db.session import SessionLocal
from app.main import app


def _register_fresh(client: TestClient) -> tuple[str, dict[str, str]]:
    uname = f"trn_{uuid.uuid4().hex[:8]}"
    r = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "TestPassword!123",
            "label": "Train Tester",
            "goal": "muscle_gain",
            "diet_type": "eggetarian",
            "allergens": [],
            "experience_level": "beginner",
            "preferred_language": "en-IN",
            "consent_sarvam": False,
        },
    )
    assert r.status_code == 200, r.text
    d = r.json()
    return d["user_id"], {
        "X-User-Id": d["user_id"],
        "Authorization": f"Bearer {d['session_token']}",
    }


def test_last_logged_empty_for_fresh_user_and_optional_weight_stays_none():
    with TestClient(app) as client:
        _user_id, headers = _register_fresh(client)
        try:
            r0 = client.get("/api/exercise/last-logged", headers=headers)
            assert r0.status_code == 200
            assert r0.json()["items"] == {}

            plan = client.get("/api/plan/today", headers=headers).json()
            ex_id = plan["plan"]["workout"]["items"][0]["id"]

            r_log = client.post(
                f"/api/workouts/{plan['plan_id']}/sets",
                headers=headers,
                json={"exercise_id": ex_id, "set_num": 1, "completed": True},
            )
            assert r_log.status_code == 200, r_log.text

            r1 = client.get("/api/exercise/last-logged", headers=headers)
            assert r1.status_code == 200
            item = r1.json()["items"][ex_id]
            assert item["weight_kg"] is None
            assert item["reps"] is None
            assert item["is_synthetic"] is False
            assert "Try 1 extra rep" in item["cue"]

            client.post("/api/readiness", headers=headers, json={"sleep_hours": 5.0})
            r_amb = client.get("/api/exercise/last-logged", headers=headers)
            assert r_amb.json()["readiness_level"] == "amber"
            assert "match or go lighter" in r_amb.json()["items"][ex_id]["cue"]

            client.post("/api/safety/flag", headers=headers, json={"region": "shoulder"})
            r_red = client.get("/api/exercise/last-logged", headers=headers)
            assert r_red.json()["readiness_level"] == "red"
            assert "skip progression" in r_red.json()["items"][ex_id]["cue"]
        finally:
            client.delete("/api/me", headers=headers)


def test_workout_set_rejects_negative_and_nan():
    with TestClient(app) as client:
        _user_id, headers = _register_fresh(client)
        try:
            plan = client.get("/api/plan/today", headers=headers).json()
            ex_id = plan["plan"]["workout"]["items"][0]["id"]
            assert (
                client.post(
                    f"/api/workouts/{plan['plan_id']}/sets",
                    headers=headers,
                    json={"exercise_id": ex_id, "weight_kg": -5.0},
                ).status_code
                == 422
            )
            assert (
                client.post(
                    f"/api/workouts/{plan['plan_id']}/sets",
                    headers=headers,
                    json={"exercise_id": ex_id, "reps": 0},
                ).status_code
                == 422
            )
            assert (
                client.post(
                    f"/api/workouts/{plan['plan_id']}/sets",
                    headers={**headers, "Content-Type": "application/json"},
                    content=f'{{"exercise_id": "{ex_id}", "weight_kg": NaN}}',
                ).status_code
                == 422
            )
        finally:
            client.delete("/api/me", headers=headers)


def test_arun_demo_seed_includes_synthetic_workout_logs():
    with SessionLocal() as db:
        ensure_demo_user(db, with_history=True)
        seed_synthetic_arun_history(db, DEMO_USER_ID)
        wk_rows = db.scalars(
            select(Event).where(
                Event.user_id == DEMO_USER_ID,
                Event.event_type == "workout_logged",
                Event.provenance == "synthetic_demo",
            )
        ).all()
        assert len(wk_rows) >= 2
