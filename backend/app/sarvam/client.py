from __future__ import annotations

import asyncio
import logging
import random
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

_MAX_RETRY_AFTER_S = 5.0
_shared_client: httpx.AsyncClient | None = None
_shared_client_loop: asyncio.AbstractEventLoop | None = None


def _get_shared_client() -> httpx.AsyncClient:
    """Return a lazily initialized module-level AsyncClient bound to the active event loop."""
    global _shared_client, _shared_client_loop
    loop = asyncio.get_running_loop()
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.AsyncClient()
        _shared_client_loop = loop
    elif _shared_client_loop is not loop:
        old_client = _shared_client
        old_loop = _shared_client_loop
        _shared_client = httpx.AsyncClient()
        _shared_client_loop = loop
        if old_loop is not None and old_loop.is_running():
            try:
                old_loop.call_soon_threadsafe(lambda c=old_client: old_loop.create_task(c.aclose()))
            except RuntimeError:
                pass
        else:
            logger.debug("Cleared shared Sarvam client created on an inactive event loop.")
    return _shared_client


async def close_shared_client() -> None:
    """Close the shared Sarvam AsyncClient during shutdown."""
    global _shared_client, _shared_client_loop
    client = _shared_client
    client_loop = _shared_client_loop
    _shared_client = None
    _shared_client_loop = None
    if client is None or client.is_closed:
        return
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None
    if client_loop is None or client_loop is current_loop:
        await client.aclose()
    elif client_loop.is_running():
        try:
            client_loop.call_soon_threadsafe(lambda c=client: client_loop.create_task(c.aclose()))
        except RuntimeError:
            pass
    else:
        logger.debug("Skipped closing shared Sarvam client from an inactive event loop.")


class SarvamError(RuntimeError):
    """Base exception for Sarvam gateway errors."""


class SarvamQuotaError(SarvamError):
    """HTTP 402 — credits exhausted; circuit breaker tripped."""


class SarvamAuthError(SarvamError):
    """HTTP 401/403 — invalid or unauthorized API key."""


class SarvamRateLimitError(SarvamError):
    """HTTP 429 — rate limit or upstream capacity exceeded."""


class SarvamRequestError(SarvamError):
    """HTTP 400/413/422 — non-retryable client/audio error."""


class SarvamUnavailableError(SarvamError):
    """Network error, timeout, or 5xx upstream failure."""


def _auth_headers() -> dict[str, str]:
    if settings.sarvam_mode() != "live":
        raise SarvamUnavailableError("Sarvam AI is unavailable or in degraded manual mode.")
    return {"api-subscription-key": settings.sarvam_api_key}


def _parse_retry_after(resp: httpx.Response) -> float:
    raw = resp.headers.get("retry-after")
    if raw:
        try:
            return min(max(float(raw.strip()), 0.5), _MAX_RETRY_AFTER_S)
        except ValueError:
            pass
    return 1.0 + random.uniform(0.0, 0.5)


async def sarvam_request(
    method: str,
    url: str,
    *,
    timeout_s: float,
    json_body: dict[str, Any] | None = None,
    files: list[tuple[str, Any]] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> httpx.Response:
    """Execute a Sarvam API request with strict timeouts, 402 circuit breaker, and safe retries."""
    headers = _auth_headers()
    if json_body is not None:
        headers["Content-Type"] = "application/json"

    timeout = httpx.Timeout(
        connect=settings.connect_timeout_s,
        read=timeout_s,
        write=timeout_s,
        pool=settings.connect_timeout_s,
    )

    is_idempotent = method.upper() in {"GET", "HEAD", "OPTIONS", "PUT", "DELETE"}
    async def _execute_with_client(client: httpx.AsyncClient) -> httpx.Response:
        last_exc: Exception | None = None
        for attempt in range(2):  # 1 initial + max 1 transient retry
            try:
                resp = await client.request(
                    method,
                    url,
                    headers=headers,
                    json=json_body,
                    files=files,
                    timeout=timeout,
                )
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                last_exc = exc
                logger.warning("Sarvam connect error on %s %s (attempt %d): %s", method, url, attempt + 1, type(exc).__name__)
                if attempt == 0:
                    await asyncio.sleep(1.0 + random.uniform(0.0, 0.5))
                    continue
                raise SarvamUnavailableError("Sarvam network error. Please try again.") from exc
            except (httpx.ReadTimeout, httpx.WriteTimeout) as exc:
                last_exc = exc
                logger.warning("Sarvam timeout on %s %s (attempt %d): %s", method, url, attempt + 1, type(exc).__name__)
                # Avoid blind retries on Read/WriteTimeout for non-idempotent POSTs (risk duplicate billing)
                if attempt == 0 and is_idempotent:
                    await asyncio.sleep(1.0 + random.uniform(0.0, 0.5))
                    continue
                raise SarvamUnavailableError("Sarvam request timed out.") from exc
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_exc = exc
                logger.warning("Sarvam network/timeout error on %s %s (attempt %d): %s", method, url, attempt + 1, type(exc).__name__)
                if attempt == 0 and is_idempotent:
                    await asyncio.sleep(1.0 + random.uniform(0.0, 0.5))
                    continue
                raise SarvamUnavailableError("Sarvam network error. Please try again.") from exc

            if 200 <= resp.status_code < 300:
                return resp

            if resp.status_code in (401, 403):
                logger.error("Sarvam authentication failed (HTTP %d).", resp.status_code)
                raise SarvamAuthError("Sarvam API authentication failed. Check API key configuration.")

            if resp.status_code == 402:
                settings.trip_quota_breaker()
                raise SarvamQuotaError("Sarvam credits exhausted (HTTP 402). Switched to manual mode.")

            if resp.status_code == 429:
                if attempt == 0:
                    await asyncio.sleep(_parse_retry_after(resp))
                    continue
                raise SarvamRateLimitError("Sarvam rate limit exceeded (HTTP 429).")

            if resp.status_code in (502, 503):
                if attempt == 0 and is_idempotent:
                    await asyncio.sleep(1.0 + random.uniform(0.0, 0.5))
                    continue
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

            logger.error("Unexpected Sarvam status HTTP %d on %s %s", resp.status_code, method, url)
            raise SarvamUnavailableError(f"Unexpected Sarvam status (HTTP {resp.status_code}).")

        logger.error("Sarvam request exhausted retries: %s", type(last_exc).__name__ if last_exc else "unknown")
        raise SarvamUnavailableError("Sarvam request failed. Please try again.")

    if transport is not None:
        async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
            return await _execute_with_client(client)
    return await _execute_with_client(_get_shared_client())
