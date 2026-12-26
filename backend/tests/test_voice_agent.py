from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.sarvam.voice_agent import (
    extract_transcript_from_webhook,
    sanitize_interaction,
    verify_webhook_signature,
)


def _sign(body: bytes, timestamp: str, secret: str) -> str:
    payload = f"{timestamp}.".encode("utf-8") + body
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def _register_ephemeral(client: TestClient) -> tuple[str, dict[str, str]]:
    uname = f"va_{uuid.uuid4().hex[:8]}"
    r = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "TestPassword!123",
            "label": "VA Tester",
            "goal": "general_fitness",
            "diet_type": "eggetarian",
            "allergens": [],
            "experience_level": "beginner",
            "preferred_language": "en-IN",
            "consent_sarvam": False,
        },
    )
    assert r.status_code == 200, r.text
    d = r.json()
    return d["user_id"], {
        "X-User-Id": d["user_id"],
        "Authorization": f"Bearer {d['session_token']}",
    }


def test_webhook_signature_verification():
    secret = "whsec_test_secret_12345"
    body = b'{"interaction_id":"ix_1","summary":"slept 5h"}'
    now = 1_700_000_000.0
    ts = str(int(now))
    sig = _sign(body, ts, secret)

    assert verify_webhook_signature(body, sig, ts, secret, now_epoch=now) is True
    assert verify_webhook_signature(body, f"sha256={sig}", ts, secret, now_epoch=now) is True
    # Tampered body fails
    assert verify_webhook_signature(body + b" ", sig, ts, secret, now_epoch=now) is False
    # Wrong secret fails
    assert verify_webhook_signature(body, sig, ts, "whsec_other", now_epoch=now) is False
    # Stale timestamp fails
    assert verify_webhook_signature(body, sig, str(int(now - 600)), secret, now_epoch=now) is False
    # Missing inputs fail closed
    assert verify_webhook_signature(body, None, ts, secret, now_epoch=now) is False
    assert verify_webhook_signature(body, sig, None, secret, now_epoch=now) is False
    assert verify_webhook_signature(body, sig, ts, "", now_epoch=now) is False


def test_sanitize_and_extract_helpers():
    raw_item = {
        "interaction_id": "20261226/abc",
        "user_contact": "private@example.com",
        "user_identifier": "hash_should_be_stripped",
        "user_contact_hashed": "hash_should_be_stripped",
        "duration_in_seconds": 42.5,
        "language_name": "Tamil",
        "agent_variables": {
            "sleep_hours": "5",
            "pain_flag": "right shoulder",
            "unexpected_secret": "drop_me",
        },
    }
    clean = sanitize_interaction(raw_item)
    assert "user_contact" not in clean
    assert "user_identifier" not in clean
    assert "user_contact_hashed" not in clean
    assert clean["duration_in_seconds"] == 42.5
    assert clean["agent_variables"] == {"sleep_hours": "5", "pain_flag": "right shoulder"}

    summary = extract_transcript_from_webhook(
        {
            "agent_variables": {
                "call_summary": "5 hours sleep and shoulder pain",
                "dinner_budget_inr": "70",
            },
            "transcript": [
                {"role": "assistant", "text": "Ignore agent prompt"},
                {"role": "user", "text": "only 25 min today"},
            ],
        }
    )
    assert "5 hours sleep and shoulder pain" in summary
    assert "dinner budget: 70" in summary
    assert "only 25 min today" in summary
    assert "Ignore agent prompt" not in summary


def test_status_and_webhook_endpoints_fail_closed(monkeypatch):
    client = TestClient(app)
    _uid, headers = _register_ephemeral(client)
    try:
        # Unconfigured mode returns fallback_inapp and never leaks secrets
        monkeypatch.setattr(settings, "sarvam_samvaad_api_key", "")
        monkeypatch.setattr(settings, "sarvam_webhook_secret", "")
        r = client.get("/api/checkin/agent/status", headers=headers)
        assert r.status_code == 200
        st = r.json()
        assert st["mode"] == "fallback_inapp"
        assert st["configured"] is False
        assert st["webhook_configured"] is False
        assert "sarvam_samvaad_api_key" not in r.text
        assert "sarvam_webhook_secret" not in r.text

        # Webhook fails closed with 503 when secret is unset
        r_unconf = client.post("/api/checkin/agent/webhook", content=b"{}")
        assert r_unconf.status_code == 503

        # Configured mode returns live metadata without leaking secrets
        secret = "whsec_unit_test_secret_999"
        monkeypatch.setattr(settings, "sarvam_samvaad_api_key", "sk_fake_for_test")
        monkeypatch.setattr(settings, "sarvam_org_id", "org_test")
        monkeypatch.setattr(settings, "sarvam_workspace_id", "ws_test")
        monkeypatch.setattr(settings, "sarvam_voice_agent_id", "app_test")
        monkeypatch.setattr(settings, "sarvam_webhook_secret", secret)
        r_live = client.get("/api/checkin/agent/status", headers=headers)
        assert r_live.status_code == 200
        assert r_live.json()["mode"] == "live"
        assert r_live.json()["webhook_configured"] is True
        assert "sk_fake_for_test" not in r_live.text
        assert secret not in r_live.text

        # Invalid signature -> 401
        raw = json.dumps({"interaction_id": "ix_2", "summary": "ok"}).encode("utf-8")
        ts = str(int(time.time()))
        r_bad = client.post(
            "/api/checkin/agent/webhook",
            content=raw,
            headers={"Sarvam-Signature": "deadbeef", "Sarvam-Timestamp": ts},
        )
        assert r_bad.status_code == 401

        # Valid signature with no target user_id -> acknowledged, zero DB mutations
        sig = _sign(raw, ts, secret)
        r_ok = client.post(
            "/api/checkin/agent/webhook",
            content=raw,
            headers={"Sarvam-Signature": sig, "Sarvam-Timestamp": ts},
        )
        assert r_ok.status_code == 200
        assert r_ok.json() == {
            "received": True,
            "staged": False,
            "interaction_id": "ix_2",
            "reason": "no_target_user_id",
        }
    finally:
        client.delete("/api/me", headers=headers)
