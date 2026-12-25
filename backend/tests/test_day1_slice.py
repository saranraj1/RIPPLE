from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.context.snapshot import build_snapshot
from app.core.config import settings
from app.db.models import Event, Interpretation, Profile
from app.db.seed import DEMO_USER_ID, ensure_demo_user
from app.db.session import _make_engine, get_db, init_db
from app.main import app


@pytest.fixture()
def test_ctx(tmp_path):
    db_file = tmp_path / "test_ripple.db"
    test_engine = _make_engine(f"sqlite:///{db_file.as_posix()}")
    init_db(test_engine)
    TestingSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client, TestingSession
    app.dependency_overrides.clear()
    test_engine.dispose()


def test_health_reports_mode(test_ctx, monkeypatch):
    client, _ = test_ctx
    monkeypatch.setattr(settings, "sarvam_api_key", "")
    r1 = client.get("/api/health")
    assert r1.status_code == 200
    assert r1.json() == {"status": "ok", "sarvam_mode": "degraded_manual"}

    monkeypatch.setattr(settings, "sarvam_api_key", "dummy-test-key")
    monkeypatch.setattr(settings, "_quota_broken_until", 0.0)
    r2 = client.get("/api/health")
    assert r2.status_code == 200
    assert r2.json() == {"status": "ok", "sarvam_mode": "live"}


def test_consent_gate_blocks_sarvam_calls(test_ctx):
    client, _ = test_ctx
    s = client.post("/api/session/demo")
    assert s.status_code == 200
    assert s.json()["profile"]["consent_sarvam_at"] is None

    r_interp = client.post("/api/interpret", json={"text": "Morning moonu idli"})
    assert r_interp.status_code == 403

    r_stt = client.post(
        "/api/voice/transcribe",
        files={"file": ("clip.wav", b"RIFF0000WAVE", "audio/wav")},
    )
    assert r_stt.status_code == 403

    # Grant then revoke consent — must clear timestamp and block again
    granted = client.post("/api/consent", json={"accepted": True})
    assert granted.status_code == 200
    assert granted.json()["consent_sarvam_at"] is not None

    revoked = client.post("/api/consent", json={"accepted": False})
    assert revoked.status_code == 200
    assert revoked.json()["consent_sarvam_at"] is None
    assert client.post("/api/interpret", json={"text": "Morning moonu idli"}).status_code == 403


def test_malformed_llm_output_never_mutates_events(test_ctx, monkeypatch):
    client, TestingSession = test_ctx
    client.post("/api/session/demo")
    client.post("/api/consent", json={"accepted": True})

    with TestingSession() as db:
        before_count = db.scalar(select(func.count()).select_from(Event))

    async def _bad_chat_json(_messages, **_kwargs):
        return {"content": "{not valid json", "latency_ms": 12.0, "model": "mock"}

    monkeypatch.setattr("app.interpret.extraction.chat_json", _bad_chat_json)
    r = client.post("/api/interpret", json={"text": "Morning moonu idli"})
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "failed"
    assert data["fallback"] == "manual"

    with TestingSession() as db:
        after_count = db.scalar(select(func.count()).select_from(Event))
        assert after_count == before_count


def test_confirm_creates_events_updates_hash_and_is_idempotent(test_ctx, monkeypatch):
    client, TestingSession = test_ctx
    demo = client.post("/api/session/demo").json()
    initial_hash = demo["snapshot_hash"]
    client.post("/api/consent", json={"accepted": True})

    good_json = json.dumps(
        {
            "intents": ["log_meal", "set_constraint", "report_readiness"],
            "meal_items": [{"name_as_said": "idli sambar", "qty": 3, "unit": None, "slot": "breakfast"}],
            "constraints": [{"type": "budget_inr", "value": 70, "scope": "today", "applies_to": "dinner"}],
            "readiness": {"sleep_hours": 5.0, "fatigue": None, "soreness": [{"region": "legs", "level": 3}], "pain": []},
            "workout_reference": {"muscle": None, "when": None},
            "needs_clarification": [],
        }
    )

    async def _good_chat_json(_messages, **_kwargs):
        return {"content": good_json, "latency_ms": 300.0, "model": "mock"}

    monkeypatch.setattr("app.interpret.extraction.chat_json", _good_chat_json)
    interp = client.post("/api/interpret", json={"text": "Morning moonu idli sambar, dinner 70, slept 5h"}).json()
    assert interp["status"] == "pending"
    interp_id = interp["interpretation_id"]

    # Confirm commits events & changes snapshot_hash
    c1 = client.post(f"/api/interpret/{interp_id}/confirm", json={"edited_proposal": interp["proposal"]})
    assert c1.status_code == 200
    c1_data = c1.json()
    assert c1_data["confirmed"] is True
    assert len(c1_data["events_created"]) == 3
    assert c1_data["snapshot_hash"] != initial_hash

    # Re-confirming returns HTTP 409
    c2 = client.post(f"/api/interpret/{interp_id}/confirm", json={"edited_proposal": interp["proposal"]})
    assert c2.status_code == 409

    # Snapshot hash is deterministic across repeated builds
    with TestingSession() as db:
        h1 = build_snapshot(db, DEMO_USER_ID).snapshot_hash
        h2 = build_snapshot(db, DEMO_USER_ID).snapshot_hash
        assert h1 == h2 == c1_data["snapshot_hash"]


def test_delete_me_cascades_all_user_data(test_ctx):
    client, TestingSession = test_ctx
    client.post("/api/session/demo")
    with TestingSession() as db:
        ensure_demo_user(db)
        db.add(
            Interpretation(
                id="int_del",
                user_id=DEMO_USER_ID,
                raw_text="test",
                proposal_json="{}",
                resolved_json="{}",
                status="pending",
                latency_ms=10.0,
                created_at="2026-12-25T00:00:00+00:00",
            )
        )
        db.commit()

    r = client.delete("/api/me")
    assert r.status_code == 200
    assert r.json()["deleted"] is True

    with TestingSession() as db:
        assert db.scalar(select(func.count()).select_from(Profile)) == 0
        assert db.scalar(select(func.count()).select_from(Event)) == 0
        assert db.scalar(select(func.count()).select_from(Interpretation)) == 0


@pytest.mark.asyncio
async def test_stt_rejects_silence_hallucinations(monkeypatch):
    import httpx
    from app.sarvam.client import SarvamRequestError
    from app.sarvam.stt import transcribe_audio

    monkeypatch.setattr(settings, "sarvam_api_key", "dummy-test-key")
    monkeypatch.setattr(settings, "_quota_broken_until", 0.0)

    def _low_conf_handler(_req):
        return httpx.Response(
            200,
            json={
                "transcript": "இப்போ வந்து ஒரு 100 rupees-க்கு வந்து ஒரு 100 rupees-க்கு வந்து ஒரு 100 rupees-க்கு.",
                "language_code": "ta-IN",
                "language_probability": 0.228,
            },
        )

    with pytest.raises(SarvamRequestError):
        await transcribe_audio(
            b"RIFF0000WAVE",
            filename="sil.wav",
            content_type="audio/wav",
            transport=httpx.MockTransport(_low_conf_handler),
        )

    def _real_handler(_req):
        return httpx.Response(
            200,
            json={
                "transcript": "Morning moonu idli sambar",
                "language_code": "ta-IN",
                "language_probability": 0.98,
            },
        )

    ok = await transcribe_audio(
        b"RIFF0000WAVE",
        filename="real.wav",
        content_type="audio/wav",
        transport=httpx.MockTransport(_real_handler),
    )
    assert ok["transcript"] == "Morning moonu idli sambar"
