from __future__ import annotations

import uuid
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.sarvam.managed_agent import parse_sse_text_deltas


def _register_ephemeral(client: TestClient, *, consent: bool = True) -> dict[str, str]:
    uname = f"ma_{uuid.uuid4().hex[:8]}"
    r = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "TestPassword!123",
            "label": "MA Tester",
            "goal": "general_fitness",
            "diet_type": "veg",
            "allergens": ["nuts"],
            "experience_level": "beginner",
            "preferred_language": "en-IN",
            "consent_sarvam": consent,
        },
    )
    assert r.status_code == 200, r.text
    d = r.json()
    return {
        "X-User-Id": d["user_id"],
        "Authorization": f"Bearer {d['session_token']}",
    }


def test_parse_sse_text_deltas_excludes_reasoning():
    sample = "\n".join(
        [
            ": open",
            'data: {"type": "start", "messageId": "m1"}',
            'data: {"type": "reasoning-delta", "delta": "INTERNAL SECRET THOUGHT"}',
            'data: {"type": "text-delta", "delta": "B12 is "}',
            'data: {"type": "text-delta", "delta": "not assessable from food logs."}',
            'data: [DONE]',
        ]
    )
    out = parse_sse_text_deltas(sample)
    assert out == "B12 is not assessable from food logs."
    assert "INTERNAL SECRET THOUGHT" not in out


def test_ask_agent_consent_fallback_and_read_only(monkeypatch):
    client = TestClient(app)

    # Without consent -> 403
    h_no_consent = _register_ephemeral(client, consent=False)
    try:
        r_denied = client.post(
            "/api/nutrition/ask-agent",
            headers=h_no_consent,
            json={"question": "Is B12 assessable from food logs?"},
        )
        assert r_denied.status_code == 403
    finally:
        client.delete("/api/me", headers=h_no_consent)

    # With consent -> fallback when unconfigured, mocked live call creates zero DB events
    headers = _register_ephemeral(client, consent=True)
    try:
        before_events = client.get("/api/events", headers=headers).json()

        monkeypatch.setattr(settings, "sarvam_managed_agent_id", "")
        r_fb = client.post(
            "/api/nutrition/ask-agent",
            headers=headers,
            json={"question": "Compare dal and soya chunks."},
        )
        assert r_fb.status_code == 200
        assert r_fb.json()["ok"] is False
        assert r_fb.json()["mode"] == "degraded_manual"
        assert r_fb.json()["read_only"] is True

        monkeypatch.setattr(settings, "sarvam_api_key", "sk_fake_test")
        monkeypatch.setattr(settings, "sarvam_managed_agent_id", "01MARP9XMYK3Z1MQRSTA02D7JY")
        mock_ask = AsyncMock(
            return_value={
                "ok": True,
                "mode": "live",
                "agent_id": "01MARP9XMYK3Z1MQRSTA02D7JY",
                "conversation_id": "conv_123",
                "reply": "Soya chunks provide the highest protein per rupee.",
                "latency_ms": 420,
                "read_only": True,
            }
        )
        monkeypatch.setattr("app.sarvam.managed_agent.ask_managed_agent", mock_ask)
        r_live = client.post(
            "/api/nutrition/ask-agent",
            headers=headers,
            json={"question": "Compare dal and soya chunks."},
        )
        assert r_live.status_code == 200
        data = r_live.json()
        assert data["ok"] is True
        assert data["mode"] == "live"
        assert data["read_only"] is True
        assert "Soya chunks" in data["reply"]

        after_events = client.get("/api/events", headers=headers).json()
        assert after_events == before_events
    finally:
        client.delete("/api/me", headers=headers)
