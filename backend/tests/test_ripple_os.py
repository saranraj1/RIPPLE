from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.main import app


def _fresh_user(client: TestClient) -> dict[str, str]:
    uname = f"os_{uuid.uuid4().hex[:8]}"
    r = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "testpassword123",
            "label": "OS Test",
            "goal": "muscle_gain",
            "diet_type": "eggetarian",
            "allergens": [],
            "experience_level": "beginner",
            "preferred_language": "en-IN",
            "consent_sarvam": False,
        },
    )
    assert r.status_code == 200
    d = r.json()
    return {
        "X-User-Id": d["user_id"],
        "Authorization": f"Bearer {d['session_token']}",
    }


def test_muscle_state_and_pain_toggle_roundtrip() -> None:
    client = TestClient(app)
    headers = _fresh_user(client)
    try:
        r0 = client.get("/api/exercise/muscle-state", headers=headers)
        assert r0.status_code == 200
        d0 = r0.json()
        assert len(d0["muscles"]) == 13
        assert d0["muscles"]["shoulders"]["state"] != "pain"

        # Flag shoulder pain (mirrors voice command -> R8)
        r_flag = client.post("/api/safety/flag", headers=headers, json={"region": "shoulder"})
        assert r_flag.status_code == 200
        assert r_flag.json()["plan"]["readiness"]["level"] == "red"

        r1 = client.get("/api/exercise/muscle-state", headers=headers)
        assert r1.status_code == 200
        assert r1.json()["muscles"]["shoulders"]["state"] == "pain"

        # Clear pain -> unlocks
        r_clear = client.post("/api/safety/clear", headers=headers, json={})
        assert r_clear.status_code == 200
        r2 = client.get("/api/exercise/muscle-state", headers=headers)
        assert r2.json()["muscles"]["shoulders"]["state"] != "pain"
    finally:
        client.delete("/api/me", headers=headers)


def test_copy_previous_meals_and_protein_per_inr_trend() -> None:
    client = TestClient(app)
    headers = _fresh_user(client)
    try:
        # Empty user -> 404 (no fake fallback)
        r_empty = client.post("/api/meals/copy-previous", headers=headers)
        assert r_empty.status_code == 404

        # Check empty protein trend stays None (never fake 0)
        r_w0 = client.get("/api/progress/week", headers=headers)
        assert r_w0.status_code == 200
        assert all(row["g_per_inr"] is None for row in r_w0.json()["daily_protein_per_inr"])

        # Seed 5-day sample log -> copy previous day succeeds
        r_seed = client.post("/api/demo/seed-5d", headers=headers)
        assert r_seed.status_code == 200

        r_copy = client.post("/api/meals/copy-previous", headers=headers)
        assert r_copy.status_code == 200
        copied = r_copy.json()
        assert copied["item_count"] >= 3
        assert copied["nutrition_day"]["logged_item_count"] >= 3

        # Protein/INR trend now has real positive values on seeded days
        r_w1 = client.get("/api/progress/week", headers=headers)
        assert r_w1.status_code == 200
        ratios = [row["g_per_inr"] for row in r_w1.json()["daily_protein_per_inr"] if row["g_per_inr"] is not None]
        assert len(ratios) >= 4
        assert all(x > 0 for x in ratios)
    finally:
        client.delete("/api/me", headers=headers)
