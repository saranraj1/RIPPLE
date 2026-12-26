from __future__ import annotations

import logging
import re
import unicodedata
from collections import OrderedDict

import httpx

from app.core.config import settings
from app.sarvam.client import SarvamError, sarvam_request

logger = logging.getLogger(__name__)
_TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")
_MAX_TRANSLIT_CACHE = 1024
_TRANSLIT_CACHE: OrderedDict[str, str] = OrderedDict()


def has_tamil_script(text: str | None) -> bool:
    if not text:
        return False
    return bool(_TAMIL_RE.search(text))


async def transliterate_to_latin(
    text: str | None,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> str | None:
    """Lazy cached Tamil -> Latin transliteration fallback.

    Live-verified 2026-12-24: returns phonetic output (e.g. 'இட்லி' -> 'Itali',
    'சாம்பார்' -> 'Champaar'). Always pass output through RapidFuzz.
    Returns None on any error so callers never block meal logging.
    """
    if not text:
        return None
    key = unicodedata.normalize("NFC", text).strip()
    if not key or len(key) > 1000:
        return None
    if key in _TRANSLIT_CACHE:
        _TRANSLIT_CACHE.move_to_end(key)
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
        data = resp.json()
        if not isinstance(data, dict):
            return None
        out = (data.get("transliterated_text") or "").strip()
        if out:
            _TRANSLIT_CACHE[key] = out
            _TRANSLIT_CACHE.move_to_end(key)
            while len(_TRANSLIT_CACHE) > _MAX_TRANSLIT_CACHE:
                _TRANSLIT_CACHE.popitem(last=False)
            return out
    except (SarvamError, ValueError, TypeError, AttributeError) as exc:
        logger.warning("transliterate failed (%s); using fallback.", type(exc).__name__)
        return None
    return None
