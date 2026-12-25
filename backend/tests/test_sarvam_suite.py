from __future__ import annotations

import json

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods
from app.db.session import _make_engine, get_db, init_db
from app.main import app
from app.sarvam.dictate import dictate_audio
from app.sarvam.doc_ai import parse_document_with_sarvam
from app.sarvam.prism import triage_input_with_prism
from app.sarvam.token_factory import generate_weekly_recap


@pytest.fixture()
def suite_ctx(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'suite.db').as_posix()}")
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
        yield client
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.mark.asyncio
async def test_dictate_audio_client_parses_transcript(monkeypatch):
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/v2/dictate")
        assert request.headers["api-subscription-key"] == "test-key"
        return httpx.Response(200, json={"text": "3 idli sambar breakfast"})

    res = await dictate_audio(
        b"fake-audio-bytes",
        filename="clip.webm",
        content_type="audio/webm",
        language_code="ta-IN",
        transport=httpx.MockTransport(handler),
    )
    assert res["text"] == "3 idli sambar breakfast"
    assert res["product"] == "sarvam_dictate"


@pytest.mark.asyncio
async def test_prism_triage_client_parses_decisions(monkeypatch):
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/v2/systemone")
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "sarvam-prism"
        return httpx.Response(
            200,
            json={
                "model": "sarvam-prism",
                "answers": {
                    "pain_risk": {"type": "noul", "noul": 0.86},
                    "intent_domain": {"type": "choice", "choice": "recovery", "confidence": 0.82},
                    "urgency": {
                        "type": "score",
                        "score": 3.6,
                        "legend": {
                            "0": "routine",
                            "1": "minor",
                            "2": "moderate",
                            "3": "high",
                            "4": "stop_and_adapt",
                        },
                    },
                },
            },
        )

    res = await triage_input_with_prism(
        "My right shoulder pinches on overhead press",
        transport=httpx.MockTransport(handler),
    )
    assert res["pain_risk"] is True
    assert res["intent_domain"] == "recovery"
    assert res["urgency"] == "stop_and_adapt"
    assert res["source"] == "sarvam_prism"


@pytest.mark.asyncio
async def test_doc_ai_client_submit_poll_results(monkeypatch):
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/doc-ai/v1/job/parse":
            return httpx.Response(200, json={"job_id": "job_123"})
        if request.url.path == "/doc-ai/v1/job/job_123/status":
            return httpx.Response(200, json={"status": "completed"})
        if request.url.path == "/doc-ai/v1/job/job_123/results":
            return httpx.Response(200, json={"pages": [{"markdown": "Dinner: 2 chapati, dal"}]})
        return httpx.Response(404, json={})

    res = await parse_document_with_sarvam(
        b"%PDF-1.4 fake menu",
        filename="menu.pdf",
        content_type="application/pdf",
        language_code="en-IN",
        transport=httpx.MockTransport(handler),
    )
    assert res["job_id"] == "job_123"
    assert "chapati" in res["text"]


@pytest.mark.asyncio
async def test_token_factory_recap_and_fallback(monkeypatch):
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")
    stats = {"complete_food_days": 5, "window_days": 7, "sets_logged": 18, "plans_generated": 4}

    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/v2/chat/completions")
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "glm5.3-flash"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "5/7 complete food days and 18 sets logged."}}]},
        )

    ok_res = await generate_weekly_recap(stats, transport=httpx.MockTransport(ok_handler))
    assert ok_res["source"] == "token_factory"
    assert "18 sets" in ok_res["recap"]

    def fail_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "down"})

    fb_res = await generate_weekly_recap(stats, transport=httpx.MockTransport(fail_handler))
    assert fb_res["source"] == "deterministic_fallback"
    assert "5/7" in fb_res["recap"]


def test_routes_consent_gates_and_degraded_fallbacks(suite_ctx, monkeypatch):
    client = suite_ctx
    monkeypatch.setattr(settings, "sarvam_api_key", "")
    headers = {"X-User-Id": DEMO_USER_ID}

    # Unconsented uploads blocked with 403
    doc_403 = client.post(
        "/api/document/parse",
        headers=headers,
        files={"file": ("menu.png", b"png-bytes", "image/png")},
    )
    assert doc_403.status_code == 403

    dict_403 = client.post(
        "/api/voice/dictate",
        headers=headers,
        files={"file": ("clip.webm", b"audio-bytes", "audio/webm")},
    )
    assert dict_403.status_code == 403

    # Prism & Progress recap fall back cleanly without API key
    triage = client.post("/api/triage/prism", headers=headers, json={"text": "shoulder pain hurts"})
    assert triage.status_code == 200
    assert triage.json()["pain_risk"] is True
    assert triage.json()["source"] == "deterministic_fallback"

    recap = client.post("/api/progress/recap", headers=headers, json={"language_code": "ta-IN"})
    assert recap.status_code == 200
    assert recap.json()["source"] == "deterministic_fallback"
    assert "0/7" in recap.json()["recap"]
