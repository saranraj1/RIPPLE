from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db.models import Event, Plan
from app.db.session import SessionLocal
from app.main import app


def _demo_headers(client: TestClient) -> tuple[dict[str, str], str]:
    r = client.post("/api/session/demo")
    assert r.status_code == 200
    data = r.json()
    return {
        "X-User-Id": data["user_id"],
        "Authorization": f"Bearer {data['session_token']}",
    }, data["user_id"]


def test_gap_rescue_honesty_gate_and_unlocked_after_seed() -> None:
    import uuid

    client = TestClient(app)
    uname = f"gaptest_{uuid.uuid4().hex[:8]}"
    r_reg = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "testpassword123",
            "label": "Gap Test",
            "goal": "muscle_gain",
            "diet_type": "eggetarian",
            "allergens": [],
            "experience_level": "beginner",
            "preferred_language": "en-IN",
            "consent_sarvam": False,
        },
    )
    assert r_reg.status_code == 200
    reg = r_reg.json()
    headers = {
        "X-User-Id": reg["user_id"],
        "Authorization": f"Bearer {reg['session_token']}",
    }

    # Fresh user: must respect R10 gate (<4 complete days)
    r_gated = client.get("/api/nutrition/gap-rescue", headers=headers)
    assert r_gated.status_code == 200
    d_gated = r_gated.json()
    assert d_gated["gated"] is True
    assert d_gated["gaps"] == []
    assert len(d_gated["sample_picks"]) >= 1
    non_assessable_codes = {x["code"] for x in d_gated["non_assessable"]}
    assert {"vit_b12_mcg", "vit_d_mcg"} == non_assessable_codes

    # Explicitly load 5-day synthetic sample log
    r_seed = client.post("/api/demo/seed-5d", headers=headers)
    assert r_seed.status_code == 200
    assert r_seed.json()["seeded_days"] == 5

    # Idempotency check: second call should add 0 duplicate meal days
    r_seed2 = client.post("/api/demo/seed-5d", headers=headers)
    assert r_seed2.status_code == 200
    assert r_seed2.json()["new_meal_days"] == 0

    # Now >=4 complete days -> Gap Rescue unlocks real diet-filtered rescues
    r_open = client.get("/api/nutrition/gap-rescue", headers=headers)
    assert r_open.status_code == 200
    d_open = r_open.json()
    assert d_open["gated"] is False
    assert d_open["complete_days"] >= 5

    # Clean up test user
    client.delete("/api/me", headers=headers)


def test_simulate_plan_is_strictly_read_only() -> None:
    client = TestClient(app)
    headers, user_id = _demo_headers(client)

    with SessionLocal() as db:
        events_before = int(
            db.scalar(select(func.count(Event.id)).where(Event.user_id == user_id)) or 0
        )
        plans_before = int(
            db.scalar(select(func.count(Plan.id)).where(Plan.user_id == user_id)) or 0
        )

    r_sim = client.post(
        "/api/plan/simulate",
        headers=headers,
        json={
            "time_min": 25,
            "budget_inr": 60,
            "gym_ok": False,
            "sleep_hours": 4.0,
            "diet_type": "vegan",
        },
    )
    assert r_sim.status_code == 200
    data = r_sim.json()
    assert data["simulated"] is True
    assert data["persisted"] is False
    assert data["plan"]["readiness"]["level"] == "red"
    assert data["plan"]["constraints"]["time_min"] == 25
    assert data["plan"]["constraints"]["budget_inr"] == 60.0
    assert data["plan"]["constraints"]["gym_ok"] is False

    with SessionLocal() as db:
        events_after = int(
            db.scalar(select(func.count(Event.id)).where(Event.user_id == user_id)) or 0
        )
        plans_after = int(
            db.scalar(select(func.count(Plan.id)).where(Plan.user_id == user_id)) or 0
        )

    assert events_after == events_before
    assert plans_after == plans_before


def test_adaptive_memory_inspect_and_clear() -> None:
    import uuid

    client = TestClient(app)
    uname = f"memtest_{uuid.uuid4().hex[:8]}"
    r_reg = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "testpassword123",
            "label": "Mem Test",
            "goal": "muscle_gain",
            "diet_type": "eggetarian",
            "allergens": [],
            "experience_level": "beginner",
            "preferred_language": "en-IN",
            "consent_sarvam": False,
        },
    )
    assert r_reg.status_code == 200
    reg = r_reg.json()
    headers = {
        "X-User-Id": reg["user_id"],
        "Authorization": f"Bearer {reg['session_token']}",
    }

    try:
        # Seed 5d sample log -> triggers ₹60 dinner repeated promotion (>=3 in 14d)
        r_seed = client.post("/api/demo/seed-5d", headers=headers)
        assert r_seed.status_code == 200

        r_mem = client.get("/api/memory", headers=headers)
        assert r_mem.status_code == 200
        mem = r_mem.json()
        assert "stated" in mem and "inferred" in mem and "feedback_counts" in mem
        assert any(p["type"] == "budget_inr" and p["value"] == 60 for p in mem["inferred"]["promotions"])

        # Dismiss then restore via clear endpoint
        r_dis = client.post(
            "/api/constraints/promote",
            headers=headers,
            json={"type": "budget_inr", "value": 60, "action": "dismiss"},
        )
        assert r_dis.status_code == 200

        r_clear = client.post(
            "/api/memory/preference/clear",
            headers=headers,
            json={"kind": "dismissed_promotion", "key": "budget_inr:60"},
        )
        assert r_clear.status_code == 200
        assert "budget_inr:60" not in r_clear.json()["memory"]["inferred"]["dismissed_promotions"]
    finally:
        client.delete("/api/me", headers=headers)
