from __future__ import annotations

import asyncio
import random
from typing import Any

import httpx

from app.core.config import settings


class SarvamError(RuntimeError):
    """Base exception for Sarvam gateway errors."""


class SarvamQuotaError(SarvamError):
    """HTTP 402 — credits exhausted; circuit breaker tripped."""


class SarvamRateLimitError(SarvamError):
    """HTTP 429 — rate limit or upstream capacity exceeded."""


class SarvamRequestError(SarvamError):
    """HTTP 400/413/422 — non-retryable client/audio error."""


class SarvamUnavailableError(SarvamError):
    """Network error, timeout, or 5xx upstream failure."""


def _auth_headers() -> dict[str, str]:
    if settings.sarvam_mode() != "live":
        raise SarvamQuotaError("Sarvam AI is unavailable or in degraded manual mode.")
    return {"api-subscription-key": settings.sarvam_api_key}


async def sarvam_request(
    method: str,
    url: str,
    *,
    timeout_s: float,
    json_body: dict[str, Any] | None = None,
    files: list[tuple[str, Any]] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> httpx.Response:
    """Execute a Sarvam API request with strict timeouts, 402 circuit breaker, and 1 retry on 429/502/503."""
    headers = _auth_headers()
    if json_body is not None:
        headers["Content-Type"] = "application/json"

    timeout = httpx.Timeout(
        connect=settings.connect_timeout_s,
        read=timeout_s,
        write=timeout_s,
        pool=settings.connect_timeout_s,
    )

    last_exc: Exception | None = None
    for attempt in range(2):  # 1 initial + max 1 jittered retry for transient errors
        try:
            async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
                resp = await client.request(
                    method,
                    url,
                    headers=headers,
                    json=json_body,
                    files=files,
                )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            last_exc = exc
            if attempt == 0:
                await asyncio.sleep(1.0 + random.uniform(0.0, 0.5))
                continue
            raise SarvamUnavailableError(f"Sarvam network/timeout error: {exc}") from exc

        if resp.status_code == 200:
            return resp

        if resp.status_code == 402:
            settings.trip_quota_breaker()
            raise SarvamQuotaError("Sarvam credits exhausted (HTTP 402). Switched to manual mode.")

        if resp.status_code in (429, 502, 503):
            if attempt == 0:
                await asyncio.sleep(1.0 + random.uniform(0.0, 0.5))
                continue
            if resp.status_code == 429:
                raise SarvamRateLimitError("Sarvam rate limit exceeded (HTTP 429).")
            raise SarvamUnavailableError(f"Sarvam upstream error (HTTP {resp.status_code}).")

        if resp.status_code in (400, 413, 422):
            detail = "Invalid request sent to Sarvam API."
            try:
                err_obj = resp.json().get("error") or {}
                if isinstance(err_obj, dict) and err_obj.get("message"):
                    detail = str(err_obj["message"])
            except Exception:
                pass
            raise SarvamRequestError(detail)

        raise SarvamUnavailableError(f"Unexpected Sarvam status (HTTP {resp.status_code}).")

    raise SarvamUnavailableError(str(last_exc or "Sarvam request failed."))
