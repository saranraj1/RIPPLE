from __future__ import annotations

import logging
import os
import time
from typing import Any

import httpx

from app.core.config import settings
from app.sarvam.client import SarvamError, SarvamUnavailableError, sarvam_request

logger = logging.getLogger(__name__)
DEFAULT_TOKEN_FACTORY_MODEL = str(
    getattr(settings, "token_factory_model", None)
    or os.getenv("RIPPLE_TOKEN_FACTORY_MODEL", "glm5.3-flash")
).strip() or "glm5.3-flash"
ALLOWED_TOKEN_FACTORY_MODELS = frozenset({DEFAULT_TOKEN_FACTORY_MODEL, "glm5.3-flash"})


def _safe_int(value: Any, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def deterministic_weekly_recap(stats: dict[str, Any]) -> str:
    """Honest deterministic recap built strictly from real SQLite progress counts."""
    food_days = _safe_int(stats.get("complete_food_days"), 0)
    window = _safe_int(stats.get("window_days"), 7)
    sets = _safe_int(stats.get("sets_logged"), 0)
    plans = _safe_int(stats.get("plans_generated"), 0)
    return (
        f"This week you completed {food_days}/{window} full food logs, "
        f"logged {sets} workout sets, and generated {plans} adaptive plan(s). "
        "Keep missing meals clearly marked rather than guessing zeros, and stay consistent with daily check-ins."
    )


async def generate_weekly_recap(
    stats: dict[str, Any],
    *,
    model: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Generate a concise weekly recap via Sarvam Token Factory open-weight models (/v2/chat/completions)."""
    chosen_model = (model or DEFAULT_TOKEN_FACTORY_MODEL).strip()
    if chosen_model not in ALLOWED_TOKEN_FACTORY_MODELS:
        chosen_model = DEFAULT_TOKEN_FACTORY_MODEL
    baseline = deterministic_weekly_recap(stats)
    food_days = _safe_int(stats.get("complete_food_days"), 0)
    window_days = _safe_int(stats.get("window_days"), 7)
    sets_logged = _safe_int(stats.get("sets_logged"), 0)
    plans_generated = _safe_int(stats.get("plans_generated"), 0)
    feedback_accept = _safe_int(stats.get("feedback_accept"), 0)
    feedback_reject = _safe_int(stats.get("feedback_reject"), 0)
    prompt = (
        "Write a concise, grounded 2-sentence weekly fitness recap using ONLY these exact verified numbers. "
        "Do NOT invent calories, weight loss, streaks, or medical claims.\n"
        f"Facts: complete_food_days={food_days}/{window_days}, "
        f"sets_logged={sets_logged}, "
        f"plans_generated={plans_generated}, "
        f"feedback_accept={feedback_accept}, "
        f"feedback_reject={feedback_reject}."
    )

    t0 = time.perf_counter()
    try:
        resp = await sarvam_request(
            "POST",
            f"{settings.sarvam_v2_base_url}/chat/completions",
            json_body={
                "model": chosen_model,
                "temperature": 0.2,
                "max_tokens": 180,
                "messages": [
                    {
                        "role": "system",
                        "content": "You write crisp, honest 2-sentence weekly recaps for a fitness app. No hype, no markdown, no invented numbers.",
                    },
                    {"role": "user", "content": prompt},
                ],
            },
            timeout_s=12.0,
            transport=transport,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        data = resp.json()
        choices = data.get("choices") if isinstance(data, dict) else None
        choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
        if choice.get("finish_reason") == "length":
            return {
                "recap": baseline,
                "model": chosen_model,
                "source": "deterministic_fallback",
                "latency_ms": latency_ms,
            }
        content = (choice.get("message") or {}).get("content") if isinstance(choice.get("message"), dict) else ""
        recap = str(content or "").strip()
        if not recap:
            return {
                "recap": baseline,
                "model": chosen_model,
                "source": "deterministic_fallback",
                "latency_ms": latency_ms,
            }
        return {
            "recap": recap[:600],
            "model": chosen_model,
            "source": "token_factory",
            "latency_ms": latency_ms,
        }
    except (SarvamError, SarvamUnavailableError, ValueError, TypeError, AttributeError) as exc:
        logger.warning("token_factory failed (%s); using fallback.", type(exc).__name__)
        return {
            "recap": baseline,
            "model": chosen_model,
            "source": "deterministic_fallback",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }
