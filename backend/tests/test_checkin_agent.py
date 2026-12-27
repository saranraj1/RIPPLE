from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.models import Event, Interpretation, Plan
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods
from app.db.session import _make_engine, get_db, init_db
from app.interpret.schemas import ConstraintProposal, RippleExtractionProposal
from app.main import app


@pytest.fixture()
def checkin_ctx(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'checkin.db').as_posix()}")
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


def test_checkin_three_turn_flow_and_pain_triage(checkin_ctx, monkeypatch):
    client, _ = checkin_ctx
    monkeypatch.setattr(settings, "sarvam_api_key", "")

    # Opening greeting
    r0 = client.post("/api/checkin/turn", json={"step": "readiness", "language_code": "en-IN"})
    assert r0.status_code == 200
    d0 = r0.json()
    assert d0["next_step"] == "readiness"
    assert d0["done"] is False
    assert "sleep" in d0["agent_reply"].lower()

    # Turn 1 -> Turn 2
    r1 = client.post(
        "/api/checkin/turn",
        json={"step": "readiness", "user_text": "Slept 5 hours, feeling tired", "language_code": "en-IN"},
    )
    assert r1.status_code == 200
    assert r1.json()["next_step"] == "safety"
    assert r1.json()["done"] is False

    # Turn 2 with pain signal -> flagged safely
    r2 = client.post(
        "/api/checkin/turn",
        json={"step": "safety", "user_text": "Sharp right shoulder pain", "language_code": "en-IN"},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["next_step"] == "constraints"
    assert d2["triage"]["pain_risk"] is True
    assert "safety" in d2["agent_reply"].lower() or "pain" in d2["agent_reply"].lower()

    # Turn 3 -> done
    r3 = client.post(
        "/api/checkin/turn",
        json={"step": "constraints", "user_text": "No gym, 30 min, 70 rupees dinner", "language_code": "en-IN"},
    )
    assert r3.status_code == 200
    assert r3.json()["next_step"] == "done"
    assert r3.json()["done"] is True


def test_checkin_complete_creates_pending_interpretation_without_mutating_state(checkin_ctx, monkeypatch):
    client, Session = checkin_ctx
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")
    client.post("/api/consent", json={"accepted": True})

    with Session() as db:
        before_events = int(db.scalar(select(func.count(Event.id)).where(Event.user_id == DEMO_USER_ID)) or 0)
        before_plans = int(db.scalar(select(func.count(Plan.id)).where(Plan.user_id == DEMO_USER_ID)) or 0)

    fake_prop = RippleExtractionProposal(
        constraints=[ConstraintProposal(type="time_min", value=30, scope="today")]
    )
    with patch("app.api.routes.voice.extract_proposal", new_callable=AsyncMock) as mock_ext:
        mock_ext.return_value = {
            "ok": True,
            "proposal": fake_prop,
            "latency_ms": 15.0,
            "attempts": 1,
        }
        res = client.post(
            "/api/checkin/complete",
            json={"turns": ["Slept 5 hours", "No pain", "30 min today"]},
        )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "pending"
    assert body["proposal"]["constraints"][0]["value"] == 30

    with Session() as db:
        after_events = int(db.scalar(select(func.count(Event.id)).where(Event.user_id == DEMO_USER_ID)) or 0)
        after_plans = int(db.scalar(select(func.count(Plan.id)).where(Plan.user_id == DEMO_USER_ID)) or 0)
        interp = db.get(Interpretation, body["interpretation_id"])
        assert interp is not None and interp.status == "pending"
        # Core invariant: check-in agent NEVER mutates events or plans before confirmation
        assert after_events == before_events
        assert after_plans == before_plans


def test_stt_language_code_forwarding_and_safe_error_passthrough(checkin_ctx, monkeypatch) -> None:
    import asyncio
    import httpx
    from app.core.config import settings
    from app.sarvam.client import SarvamRequestError
    from app.sarvam.stt import transcribe_audio

    client, Session = checkin_ctx
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")
    captured_langs: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        # Extract multipart language_code field value
        body_text = req.content.decode("latin-1")
        if 'name="language_code"' in body_text:
            part = body_text.split('name="language_code"', 1)[1]
            val = part.split("\r\n\r\n", 1)[1].split("\r\n", 1)[0]
            captured_langs.append(val)
        return httpx.Response(
            200,
            json={"request_id": "r1", "transcript": "2 idli", "language_code": "ta-IN", "language_probability": 0.25},
        )

    transport = httpx.MockTransport(handler)
    # Explicit language_code bypasses low auto-detect probability rejection
    res_ta = asyncio.run(
        transcribe_audio(b"RIFF1234WAVE", filename="a.wav", content_type="audio/wav", language_code="ta-IN", transport=transport)
    )
    assert res_ta["transcript"] == "2 idli"
    assert captured_langs[-1] == "ta-IN"

    # Auto-detect ("unknown") still rejects low language_probability (< 0.45)
    try:
        asyncio.run(
            transcribe_audio(b"RIFF1234WAVE", filename="a.wav", content_type="audio/wav", language_code="unknown", transport=transport)
        )
        raise AssertionError("Expected SarvamRequestError for low auto-detect confidence")
    except SarvamRequestError as exc:
        assert "No clear speech detected" in str(exc)

    # Route-level forwarding & safe error passthrough
    from app.db.models import Profile
    from datetime import datetime, timezone

    with Session() as db:
        prof = db.get(Profile, DEMO_USER_ID)
        assert prof is not None
        prof.consent_sarvam_at = datetime.now(timezone.utc).isoformat()
        db.commit()

    seen: list[str] = []

    async def fake_transcribe_ok(*args, **kwargs):
        seen.append(kwargs.get("language_code", ""))
        return {"transcript": "30 min only", "language_code": kwargs.get("language_code")}

    with patch("app.api.routes.voice.transcribe_audio", side_effect=fake_transcribe_ok):
        for raw, expected in [("en-IN", "en-IN"), ("ta-IN", "ta-IN"), ("unknown", "unknown")]:
            resp = client.post(
                "/api/voice/transcribe",
                files={"file": ("clip.wav", b"RIFF1234WAVE", "audio/wav")},
                data={"language_code": raw},
            )
            assert resp.status_code == 200
            assert seen[-1] == expected

    async def fake_no_speech(*args, **kwargs):
        raise SarvamRequestError("No clear speech detected (mic may be muted).")

    with patch("app.api.routes.voice.transcribe_audio", side_effect=fake_no_speech):
        resp = client.post(
            "/api/voice/transcribe",
            files={"file": ("clip.wav", b"RIFF1234WAVE", "audio/wav")},
            data={"language_code": "unknown"},
        )
        assert resp.status_code == 400
        assert "No clear speech detected" in resp.json()["detail"]

    async def fake_raw_upstream(*args, **kwargs):
        raise SarvamRequestError("upstream secret stack trace 400")

    with patch("app.api.routes.voice.transcribe_audio", side_effect=fake_raw_upstream):
        resp = client.post(
            "/api/voice/transcribe",
            files={"file": ("clip.wav", b"RIFF1234WAVE", "audio/wav")},
            data={"language_code": "en-IN"},
        )
        assert resp.status_code == 400
        assert resp.json()["detail"] == "Invalid speech transcription request."
