from __future__ import annotations

import re

import httpx

from app.core.config import settings
from app.sarvam.client import SarvamError, sarvam_request

_TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")
_TRANSLIT_CACHE: dict[str, str] = {}


def has_tamil_script(text: str) -> bool:
    return bool(_TAMIL_RE.search(text))


async def transliterate_to_latin(
    text: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> str | None:
    """Lazy cached Tamil -> Latin transliteration fallback.

    Live-verified 2026-12-24: returns phonetic output (e.g. 'இட்லி' -> 'Itali',
    'சாம்பார்' -> 'Champaar'). Always pass output through RapidFuzz.
    Returns None on any error so callers never block meal logging.
    """
    key = text.strip()
    if not key or len(key) > 1000:
        return None
    if key in _TRANSLIT_CACHE:
        return _TRANSLIT_CACHE[key]
    if settings.sarvam_mode() != "live":
        return None

    payload = {
        "input": key,
        "source_language_code": "ta-IN",
        "target_language_code": "en-IN",
    }
    try:
        resp = await sarvam_request(
            "POST",
            f"{settings.sarvam_base_url}/transliterate",
            timeout_s=settings.translit_timeout_s,
            json_body=payload,
            transport=transport,
        )
        out = (resp.json().get("transliterated_text") or "").strip()
        if out:
            _TRANSLIT_CACHE[key] = out
            return out
    except SarvamError:
        return None
    return None
