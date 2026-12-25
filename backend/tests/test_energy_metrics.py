from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.main import app


def _fresh_user(client: TestClient) -> dict[str, str]:
    uname = f"eng_{uuid.uuid4().hex[:8]}"
    r = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "testpassword123",
            "label": "Energy Test",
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


def test_energy_metrics_bmi_indian_cutoffs_and_targets() -> None:
    client = TestClient(app)
    headers = _fresh_user(client)
    try:
        # Fresh user with no body metrics -> honest None (never fabricated defaults)
        r0 = client.get("/api/nutrition/energy", headers=headers)
        assert r0.status_code == 200
        assert r0.json()["has_metrics"] is False
        assert r0.json()["bmi"] is None
        assert r0.json()["logged_kcal"] is None

        # Update body metrics: 22y, 175cm, 70kg -> BMI = 22.9 (Normal Asian-Indian)
        r_upd = client.patch(
            "/api/nutrition/body-metrics",
            headers=headers,
            json={"age": 22, "height_cm": 175, "weight_kg": 70, "goal": "muscle_gain"},
        )
        assert r_upd.status_code == 200
        d = r_upd.json()
        assert d["has_metrics"] is True
        assert d["bmi"]["value"] == 22.9
        assert "Normal" in d["bmi"]["category"]
        assert d["bmr"]["low"] < d["bmr"]["midpoint"] < d["bmr"]["high"]
        t = d["targets"]
        assert t["fat_loss"]["kcal"] < t["maintenance"]["kcal"] < t["muscle_gain"]["kcal"]
        assert d["active_target_kcal"] == t["muscle_gain"]["kcal"]

        # Log 1 real item -> logged_kcal becomes real positive number
        r_foods = client.get("/api/foods/search?q=idli", headers=headers)
        fid = r_foods.json()["items"][0]["id"]
        r_log = client.post(
            "/api/meals",
            headers=headers,
            json={"slot": "breakfast", "items": [{"food_id": fid, "qty": 2}]},
        )
        assert r_log.status_code == 200

        r_after = client.get("/api/nutrition/energy?activity=light", headers=headers)
        assert r_after.status_code == 200
        d2 = r_after.json()
        assert d2["logged_kcal"] is not None and d2["logged_kcal"] > 0
        assert d2["remaining_kcal"] == d2["active_target_kcal"] - d2["logged_kcal"]
    finally:
        client.delete("/api/me", headers=headers)
