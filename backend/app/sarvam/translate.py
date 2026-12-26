from __future__ import annotations

import logging
from collections import OrderedDict

import httpx

from app.core.config import settings
from app.core.languages import normalize_language_code
from app.sarvam.client import SarvamError, sarvam_request

logger = logging.getLogger(__name__)
TRANSLATE_CACHE_MAX = 512
_TRANSLATE_CACHE: OrderedDict[tuple[str, str, str], str] = OrderedDict()


async def translate_text(
    text: str,
    *,
    source_language_code: str = "en-IN",
    target_language_code: str = "ta-IN",
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[str, bool]:
    """Translate text using Sarvam Mayura (/translate).

    Returns (translated_text, was_translated). Falls back gracefully to original text
    if target matches source or on any upstream error so callers never fail.
    """
    src = normalize_language_code(source_language_code)
    tgt = normalize_language_code(target_language_code)
    cleaned = (text or "").strip()[:1000]
    if not cleaned or src == tgt:
        return cleaned, False

    key = (cleaned, src, tgt)
    cached = _TRANSLATE_CACHE.get(key)
    if cached is not None:
        _TRANSLATE_CACHE.move_to_end(key)
        return cached, True

    payload = {
        "input": cleaned,
        "source_language_code": src,
        "target_language_code": tgt,
        "speaker_gender": "Male",
        "mode": "formal",
        "model": "mayura:v1",
        "enable_preprocessing": True,
    }
    try:
        resp = await sarvam_request(
            "POST",
            f"{settings.sarvam_base_url}/translate",
            json_body=payload,
            timeout_s=10.0,
            transport=transport,
        )
        data = resp.json()
        translated = (data.get("translated_text") or "").strip() if isinstance(data, dict) else ""
        if not translated:
            return cleaned, False
        _TRANSLATE_CACHE[key] = translated
        _TRANSLATE_CACHE.move_to_end(key)
        while len(_TRANSLATE_CACHE) > TRANSLATE_CACHE_MAX:
            _TRANSLATE_CACHE.popitem(last=False)
        return translated, True
    except (SarvamError, ValueError, TypeError, AttributeError) as exc:
        logger.warning("translate failed (%s); using fallback.", type(exc).__name__)
        return cleaned, False
