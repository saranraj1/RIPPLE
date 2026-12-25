from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.models import User
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods
from app.db.session import _make_engine, get_db, init_db
from app.main import app


@pytest.fixture()
def auth_ctx(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'auth.db').as_posix()}")
    init_db(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    def _override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override
    with Session() as db:
        seed_foods(db)
        seed_exercises(db)
        ensure_demo_user(db, with_history=False)
    with TestClient(app) as client:
        yield client, Session
    app.dependency_overrides.clear()
    engine.dispose()


def test_list_languages_has_ten_indian_languages(auth_ctx):
    client, _ = auth_ctx
    res = client.get("/api/languages")
    assert res.status_code == 200
    items = res.json()["items"]
    indian = [x for x in items if x["code"] != "en-IN"]
    assert len(indian) == 10


def test_register_login_language_and_pain_seed(auth_ctx):
    client, Session = auth_ctx
    reg = client.post(
        "/api/auth/register",
        json={
            "username": "karthik_fit",
            "password": "safe_pin_123",
            "label": "Karthik",
            "preferred_language": "hi-IN",
            "goal": "muscle_gain",
            "experience_level": "beginner",
            "age": 21,
            "weight_kg": 68.0,
            "diet_type": "veg",
            "allergens": ["nuts"],
            "dinner_budget_inr": 70.0,
            "gym_ok": False,
            "equipment": ["bodyweight"],
            "time_min": 30,
            "pain_regions": ["right shoulder"],
            "consent_sarvam": True,
        },
    )
    assert reg.status_code == 200
    data = reg.json()
    assert data["label"] == "Karthik"
    assert data["username"] == "karthik_fit"
    assert data["is_synthetic"] is False
    assert data["profile"]["preferred_language"] == "hi-IN"
    assert data["plan_bundle"]["plan"]["constraints"]["gym_ok"] is False
    assert any(ev["event_type"] == "safety_flag_raised" for ev in data["events"])

    # Password is stored hashed (scrypt), never plaintext
    with Session() as db:
        u = db.get(User, data["user_id"])
        assert u is not None
        assert u.password_hash is not None
        assert u.password_hash.startswith("scrypt$")
        assert "safe_pin_123" not in u.password_hash

    # Duplicate username rejected
    dup = client.post("/api/auth/register", json={"username": "karthik_fit", "password": "other_password"})
    assert dup.status_code == 409

    # Reserved demo username rejected
    demo_reg = client.post("/api/auth/register", json={"username": DEMO_USER_ID, "password": "password1"})
    assert demo_reg.status_code == 400

    # Wrong password rejected
    bad_login = client.post("/api/auth/login", json={"username": "karthik_fit", "password": "wrong"})
    assert bad_login.status_code == 401

    # Good login succeeds
    good_login = client.post("/api/auth/login", json={"username": "karthik_fit", "password": "safe_pin_123"})
    assert good_login.status_code == 200
    tok = good_login.json()["session_token"]

    # Update interaction language via signed token
    lang_res = client.put(
        "/api/profile/language",
        json={"preferred_language": "te-IN"},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert lang_res.status_code == 200
    assert lang_res.json()["preferred_language"] == "te-IN"


def test_onboarding_parse_degraded_manual_fallback(auth_ctx, monkeypatch):
    client, _ = auth_ctx
    monkeypatch.setattr(settings, "sarvam_api_key", "")
    res = client.post(
        "/api/onboarding/parse",
        json={"text": "I am 22, veg, 30 min workouts, 70 rupees dinner"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is False
    assert body["fallback"] == "manual"
