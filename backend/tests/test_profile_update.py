from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.main import app


def _register_user(client: TestClient) -> dict[str, str]:
    uname = f"prof_{uuid.uuid4().hex[:8]}"
    r = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "TestPassword!123",
            "label": "Arun Initial",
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
    return {
        "X-User-Id": d["user_id"],
        "Authorization": f"Bearer {d['session_token']}",
    }


def test_patch_profile_persists_normalizes_and_rebuilds_plan():
    with TestClient(app) as client:
        headers = _register_user(client)
        try:
            r = client.patch(
                "/api/me/profile",
                headers=headers,
                json={
                    "label": "Arun Updated",
                    "age": 21,
                    "height_cm": 174,
                    "weight_kg": 68.5,
                    "goal": "fat_loss",
                    "experience_level": "intermediate",
                    "diet_type": "veg",
                    "allergens": ["Nuts", "nuts", " Dairy "],
                    "preferred_language": "hi-IN",
                    "time_min": 30,
                    "dinner_budget_inr": 65,
                    "gym_ok": False,
                    "equipment": ["bodyweight", "dumbbells"],
                },
            )
            assert r.status_code == 200, r.text
            data = r.json()
            prof = data["profile"]
            assert prof["label"] == "Arun Updated"
            assert prof["age"] == 21
            assert prof["height_cm"] == 174
            assert prof["weight_kg"] == 68.5
            assert prof["goal"] == "fat_loss"
            assert prof["experience_level"] == "intermediate"
            assert prof["diet_type"] == "vegetarian"
            assert prof["allergens"] == ["nuts", "dairy"]
            assert prof["preferred_language"] == "hi-IN"
            assert prof["standing_constraints"]["time_min"] == 30
            assert prof["standing_constraints"]["dinner_budget_inr"] == 65.0
            assert prof["standing_constraints"]["gym_ok"] is False
            assert prof["standing_constraints"]["equipment"] == ["bodyweight", "dumbbells"]
            assert "plan_bundle" in data and data["plan_bundle"]["plan"]["constraints"]["time_min"] == 30
            assert data["plan_bundle"]["plan"]["constraints"]["gym_ok"] is False

            # GET /api/me/profile matches persisted values
            g = client.get("/api/me/profile", headers=headers)
            assert g.status_code == 200
            gp = g.json()
            assert gp["label"] == "Arun Updated"
            assert gp["diet_type"] == "vegetarian"
            assert gp["preferred_language"] == "hi-IN"
            assert gp["username"] is not None
        finally:
            client.delete("/api/me", headers=headers)


def test_patch_profile_validation_rejects_bad_inputs():
    with TestClient(app) as client:
        headers = _register_user(client)
        try:
            # extra field
            assert client.patch("/api/me/profile", headers=headers, json={"bogus": 1}).status_code == 422
            # negative dinner budget
            assert client.patch("/api/me/profile", headers=headers, json={"dinner_budget_inr": -10}).status_code == 422
            # age < 14
            assert client.patch("/api/me/profile", headers=headers, json={"age": 13}).status_code == 422
            # non-finite float string
            assert (
                client.patch(
                    "/api/me/profile",
                    headers={**headers, "Content-Type": "application/json"},
                    content='{"weight_kg": NaN}',
                ).status_code
                == 422
            )
        finally:
            client.delete("/api/me", headers=headers)


def test_patch_profile_unauthenticated_returns_401(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "env", "production")
    with TestClient(app) as client:
        r = client.patch("/api/me/profile", json={"label": "Hacker"})
        assert r.status_code == 401
