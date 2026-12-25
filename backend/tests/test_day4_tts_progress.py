from __future__ import annotations

import base64

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.db.session import _make_engine, get_db, init_db
from app.main import app


@pytest.fixture()
def test_ctx(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'd4.db').as_posix()}")
    init_db(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    def _override():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as client:
        yield client, TestingSession
    app.dependency_overrides.clear()
    engine.dispose()


def test_tts_requires_consent_and_caches_sha256(test_ctx, monkeypatch):
    client, _ = test_ctx
    client.post("/api/session/demo")

    # Blocked before consent
    assert client.post("/api/tts", json={"text": "test"}).status_code == 403

    client.post("/api/consent", json={"accepted": True})

    calls = {"n": 0}
    fake_wav = base64.b64encode(b"RIFF0000WAVEfmt ").decode("ascii")

    class _FakeResp:
        def json(self):
            return {"request_id": "req_1", "audios": [fake_wav]}

    async def _fake_sarvam_request(*_args, **_kwargs):
        calls["n"] += 1
        return _FakeResp()

    monkeypatch.setattr("app.sarvam.tts.sarvam_request", _fake_sarvam_request)

    r1 = client.post("/api/tts", json={"text": "Dinner ₹68, 28 min workout"})
    assert r1.status_code == 200
    assert r1.json()["cached"] is False
    assert calls["n"] == 1

    # Second identical call hits SQLite cache without calling upstream
    r2 = client.post("/api/tts", json={"text": "Dinner ₹68, 28 min workout"})
    assert r2.status_code == 200
    assert r2.json()["cached"] is True
    assert calls["n"] == 1


def test_progress_week_endpoint(test_ctx):
    client, _ = test_ctx
    client.post("/api/session/demo")
    pb = client.get("/api/plan/today").json()
    client.post(
        f"/api/workouts/{pb['plan_id']}/sets",
        json={"exercise_id": "db_row", "set_num": 1, "reps": 10, "completed": True},
    )
    client.post(
        "/api/feedback",
        json={"plan_id": pb["plan_id"], "target_type": "plan", "target_id": pb["plan_id"], "action": "accept"},
    )
    prog = client.get("/api/progress/week").json()
    assert prog["complete_food_days"] == 5
    assert prog["sets_logged"] >= 1
    assert prog["feedback_summary"]["accept"] == 1
