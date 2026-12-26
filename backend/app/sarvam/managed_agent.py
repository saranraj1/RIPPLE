from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any

import httpx

from app.core.config import settings
from app.sarvam.client import (
    SarvamAuthError,
    SarvamQuotaError,
    SarvamRateLimitError,
    SarvamUnavailableError,
)

logger = logging.getLogger(__name__)


def _managed_headers() -> dict[str, str]:
    """Headers required by Sarvam Managed Agents (Bearer + X-Panja-Origin)."""
    return {
        "Authorization": f"Bearer {settings.sarvam_api_key}",
        "X-Panja-Origin": "managed_agents",
        "Content-Type": "application/json",
    }


def parse_sse_text_deltas(sse_text: str) -> str:
    """Extract only final assistant text deltas from a Managed Agents SSE stream.

    Intentionally excludes reasoning-delta events and internal metadata.
    """
    chunks: list[str] = []
    for raw_line in sse_text.splitlines():
        line = raw_line.strip()
        if not line.startswith("data:"):
            continue
        payload_str = line[5:].strip()
        if not payload_str or payload_str == "[DONE]":
            continue
        try:
            event = json.loads(payload_str)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("type") == "text-delta":
            delta = event.get("delta")
            if isinstance(delta, str):
                chunks.append(delta)
    return "".join(chunks).strip()


def _raise_for_status(resp: httpx.Response, stage: str) -> None:
    if resp.status_code in (401, 403):
        raise SarvamAuthError(f"Sarvam Managed Agent authentication rejected during {stage}.")
    if resp.status_code == 402:
        settings.trip_quota_breaker()
        raise SarvamQuotaError("Sarvam credits exhausted.")
    if resp.status_code == 429:
        raise SarvamRateLimitError("Sarvam Managed Agent rate limit reached.")
    if resp.status_code >= 500:
        raise SarvamUnavailableError(f"Sarvam Managed Agent service unavailable ({stage}).")
    if resp.status_code >= 400:
        raise SarvamUnavailableError(f"Sarvam Managed Agent returned HTTP {resp.status_code} ({stage}).")


async def ask_managed_agent(
    question: str,
    *,
    context_summary: str | None = None,
    end_user_id: str | None = None,
) -> dict[str, Any]:
    """Send a read-only advisory nutrition/safety question to the deployed Managed Agent.

    Never mutates RIPPLE's database, meal logs, or plan state.
    """
    if settings.managed_agent_mode() != "live":
        return {
            "ok": False,
            "mode": "degraded_manual",
            "agent_id": None,
            "conversation_id": None,
            "reply": None,
            "latency_ms": 0,
            "error": "Managed Agent is not configured in this environment.",
        }

    cleaned_q = question.strip()[:800]
    if not cleaned_q:
        raise ValueError("Question cannot be empty.")

    prompt = f"{context_summary.strip()}\n\nQuestion: {cleaned_q}" if context_summary else cleaned_q
    base = settings.sarvam_managed_agents_base_url.rstrip("/")
    agent_id = settings.sarvam_managed_agent_id
    t0 = time.monotonic()

    conv_body: dict[str, Any] = {"agent_id": agent_id}
    if end_user_id:
        conv_body["end_user_id"] = end_user_id[:128]

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            r_conv = await client.post(
                f"{base}/v1/conversations",
                headers=_managed_headers(),
                json=conv_body,
            )
            _raise_for_status(r_conv, "conversation_create")
            conv_data = r_conv.json()
            conv_id = str(conv_data.get("id") or "")
            if not conv_id:
                raise SarvamUnavailableError("Managed Agent did not return a conversation ID.")

            msg_payload = {
                "id": conv_id,
                "message": {
                    "id": f"msg_{uuid.uuid4().hex[:16]}",
                    "role": "user",
                    "parts": [{"type": "text", "text": prompt}],
                },
            }
            r_resp = await client.post(
                f"{base}/v1/responses",
                headers=_managed_headers(),
                json=msg_payload,
            )
            _raise_for_status(r_resp, "response_stream")
            reply = parse_sse_text_deltas(r_resp.text)
    except httpx.HTTPError as exc:
        logger.warning("Managed Agent HTTP error: %s", type(exc).__name__)
        raise SarvamUnavailableError("Sarvam Managed Agent is temporarily unreachable.") from exc

    latency_ms = int((time.monotonic() - t0) * 1000)
    if not reply:
        return {
            "ok": False,
            "mode": "live",
            "agent_id": agent_id,
            "conversation_id": conv_id,
            "reply": None,
            "latency_ms": latency_ms,
            "error": "Agent returned an empty response.",
        }

    return {
        "ok": True,
        "mode": "live",
        "agent_id": agent_id,
        "conversation_id": conv_id,
        "reply": reply,
        "latency_ms": latency_ms,
        "read_only": True,
    }
