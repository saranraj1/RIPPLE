from __future__ import annotations

import hashlib
import hmac
import logging
import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import settings
from app.sarvam.client import (
    SarvamAuthError,
    SarvamQuotaError,
    SarvamRateLimitError,
    SarvamUnavailableError,
    _get_shared_client,
)

logger = logging.getLogger(__name__)

MAX_WEBHOOK_AGE_SECONDS = 300
SAFE_AGENT_VARIABLE_KEYS = (
    "user_name",
    "sleep_hours",
    "pain_flag",
    "workout_minutes",
    "gym_access",
    "dinner_budget_inr",
    "checkin_outcome",
    "call_summary",
)


def _parse_timestamp_epoch(raw_ts: str) -> float | None:
    cleaned = raw_ts.strip()
    if not cleaned:
        return None
    ts_epoch: float | None = None
    try:
        ts_epoch = float(cleaned)
    except ValueError:
        try:
            iso = cleaned.replace("Z", "+00:00")
            dt = datetime.fromisoformat(iso)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            ts_epoch = dt.timestamp()
        except ValueError:
            return None
    if not math.isfinite(ts_epoch):
        return None
    return ts_epoch


def verify_webhook_signature(
    raw_body: bytes,
    signature: str | None,
    timestamp: str | None,
    secret: str | None = None,
    *,
    max_age_seconds: int = MAX_WEBHOOK_AGE_SECONDS,
    now_epoch: float | None = None,
) -> bool:
    """Verify Sarvam Samvaad webhook HMAC-SHA256 signature.

    Per Sarvam's delivery spec:
      headers: Sarvam-Signature, Sarvam-Timestamp
      digest:  HMAC-SHA256(secret_including_whsec_prefix, f"{timestamp}.{raw_body}")
    Fails closed if secret, signature, or timestamp is missing or stale.
    """
    active_secret = (settings.sarvam_webhook_secret if secret is None else secret).strip()
    sig = (signature or "").strip()
    ts = (timestamp or "").strip()
    if not active_secret or not sig or not ts:
        return False

    ts_epoch = _parse_timestamp_epoch(ts)
    if ts_epoch is None:
        return False
    current = time.time() if now_epoch is None else now_epoch
    if abs(current - ts_epoch) > max_age_seconds:
        return False

    if sig.lower().startswith("sha256="):
        sig = sig.split("=", 1)[1].strip()

    signed_payload = f"{ts}.".encode("utf-8") + raw_body
    expected = hmac.new(active_secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.lower(), sig.lower())


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None or isinstance(value, bool):
        return default
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else default
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def sanitize_interaction(item: dict[str, Any]) -> dict[str, Any]:
    """Strip PII fields (user_contact, user_identifier, hashes) from Samvaad analytics rows."""
    raw_vars = item.get("agent_variables") if isinstance(item.get("agent_variables"), dict) else {}
    safe_vars = {
        k: raw_vars[k]
        for k in SAFE_AGENT_VARIABLE_KEYS
        if k in raw_vars and raw_vars[k] is not None and str(raw_vars[k]).strip() != ""
    }
    return {
        "interaction_id": str(item.get("interaction_id") or ""),
        "duration_in_seconds": _safe_float(item.get("duration_in_seconds"), 0.0),
        "start_datetime": item.get("start_datetime"),
        "end_datetime": item.get("end_datetime"),
        "language_name": item.get("language_name") or "English",
        "num_messages": _safe_int(item.get("num_messages"), 0),
        "channel_type": item.get("channel_type"),
        "channel_direction": item.get("channel_direction"),
        "ended_by": item.get("ended_by"),
        "goal_overall_status": item.get("goal_overall_status"),
        "is_debug_call": bool(item.get("is_debug_call")),
        "agent_variables": safe_vars,
    }


def extract_transcript_from_webhook(payload: dict[str, Any]) -> str:
    """Build a bounded plain-text summary from a Samvaad webhook payload for ConfirmCard review."""
    parts: list[str] = []

    raw_vars = payload.get("agent_variables")
    if isinstance(raw_vars, dict):
        summary = raw_vars.get("call_summary")
        if isinstance(summary, str) and summary.strip():
            parts.append(summary.strip())
        for label, key in (
            ("sleep hours", "sleep_hours"),
            ("pain", "pain_flag"),
            ("time min", "workout_minutes"),
            ("gym", "gym_access"),
            ("dinner budget", "dinner_budget_inr"),
        ):
            val = raw_vars.get(key)
            if val is not None and str(val).strip():
                parts.append(f"{label}: {str(val).strip()}")

    for key in ("transcript", "summary", "call_summary"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            if val.strip() not in parts:
                parts.append(val.strip())
        elif isinstance(val, list):
            for entry in val[:20]:
                if isinstance(entry, dict):
                    role = str(entry.get("role") or entry.get("speaker") or "").lower()
                    text = str(entry.get("text") or entry.get("content") or "").strip()
                    if text and role != "assistant" and role != "agent":
                        parts.append(text)
                elif isinstance(entry, str) and entry.strip():
                    parts.append(entry.strip())

    return ". ".join(parts)[:2000]


def get_voice_agent_status() -> dict[str, Any]:
    """Return safe, non-secret status metadata for the Samvaad Voice Agent."""
    mode = settings.voice_agent_mode()
    return {
        "mode": mode,
        "configured": mode == "live",
        "webhook_configured": bool(settings.sarvam_webhook_secret),
        "agent_id": settings.sarvam_voice_agent_id if mode == "live" else None,
        "deployment_id": settings.sarvam_voice_agent_deployment_id or None,
        "phone_number": settings.sarvam_voice_agent_phone or None,
        "voice": "Arun - Support Agent",
        "languages": ["English", "Tamil", "Hindi"],
        "fallback_mode": "inapp_checkin_loop",
    }


async def list_recent_interactions(limit: int = 5, days: int = 30) -> list[dict[str, Any]]:
    """Fetch recent Samvaad call metadata via the official Analytics API (read-only)."""
    if settings.voice_agent_mode() != "live":
        return []
    bounded_limit = max(1, min(limit, 10))
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=max(1, min(days, 90)))
    org_id = quote(settings.sarvam_org_id, safe="")
    workspace_id = quote(settings.sarvam_workspace_id, safe="")
    agent_id = quote(settings.sarvam_voice_agent_id, safe="")
    url = (
        f"{settings.sarvam_apps_base_url.rstrip('/')}/analytics/v1/"
        f"{org_id}/{workspace_id}/"
        f"{agent_id}/interactions"
    )
    params = {
        "start_datetime": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end_datetime": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "limit": bounded_limit,
        "offset": 0,
    }
    try:
        client = _get_shared_client()
        resp = await client.get(
            url,
            headers={"X-API-Key": settings.sarvam_samvaad_api_key},
            params=params,
            timeout=settings.llm_timeout_s,
        )
    except httpx.HTTPError as exc:
        logger.warning("Samvaad analytics request failed: %s", type(exc).__name__)
        raise SarvamUnavailableError("Samvaad Voice Agent analytics temporarily unreachable.") from exc

    if resp.status_code == 401 or resp.status_code == 403:
        raise SarvamAuthError("Samvaad API key rejected.")
    if resp.status_code == 402:
        settings.trip_quota_breaker()
        raise SarvamQuotaError("Sarvam credits exhausted.")
    if resp.status_code == 429:
        raise SarvamRateLimitError("Samvaad analytics rate limit reached.")
    if resp.status_code >= 500:
        raise SarvamUnavailableError("Samvaad analytics service unavailable.")
    if resp.status_code >= 400:
        raise SarvamUnavailableError(f"Samvaad analytics returned HTTP {resp.status_code}.")

    try:
        data = resp.json()
    except ValueError as exc:
        raise SarvamUnavailableError("Samvaad analytics returned invalid JSON.") from exc
    if not isinstance(data, dict):
        raise SarvamUnavailableError("Samvaad analytics returned unexpected payload.")
    items = data.get("items")
    if not isinstance(items, list):
        return []
    return [sanitize_interaction(item) for item in items if isinstance(item, dict)]
