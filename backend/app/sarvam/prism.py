from __future__ import annotations

import time
from typing import Any

import httpx

from app.core.config import settings
from app.sarvam.client import SarvamUnavailableError, sarvam_request

PAIN_KEYWORDS = (
    "pain",
    "hurt",
    "hurts",
    "ache",
    "injury",
    "sharp",
    "pinch",
    "swollen",
    "strain",
    "tear",
    "வலி",
    "दर्द",
)


def deterministic_triage_fallback(user_text: str) -> dict[str, Any]:
    """Safe offline/manual fallback for safety triage when Sarvam Prism is unavailable."""
    low = (user_text or "").lower()
    has_pain = any(kw in low for kw in PAIN_KEYWORDS)
    if any(k in low for k in ("meal", "ate", "eat", "idli", "dosa", "egg", "dinner", "lunch", "breakfast")):
        domain = "nutrition"
    elif any(k in low for k in ("workout", "gym", "set", "squat", "bench", "press", "row", "pain", "sore")):
        domain = "workout"
    else:
        domain = "general"
    return {
        "pain_risk": has_pain,
        "intent_domain": domain,
        "urgency": "high" if has_pain else "normal",
        "source": "deterministic_fallback",
        "latency_ms": 0.0,
    }


async def triage_input_with_prism(
    user_text: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Run structured safety & routing triage via Sarvam Prism (POST /v2/systemone)."""
    cleaned = (user_text or "").strip()[:1500]
    if not cleaned:
        return deterministic_triage_fallback("")

    payload = {
        "model": "sarvam-prism",
        "state": cleaned,
        "questions": {
            "pain_risk": {
                "type": "noul",
                "instructions": "Does the user mention joint pain, sharp pain, pinching, or injury risk?",
            },
            "intent_domain": {
                "type": "choice",
                "instructions": "Which fitness domain is the user mainly updating?",
                "criteria": {
                    "workout": "Exercises, gym access, sets, reps, workout time, or muscle soreness",
                    "nutrition": "Meals eaten, food menu, protein, calories, or dinner budget",
                    "recovery": "Sleep duration, fatigue, rest, or pain/injury recovery",
                },
            },
            "urgency": {
                "type": "score",
                "instructions": "How urgently should today's plan adapt for safety?",
                "criteria": ["routine", "minor", "moderate", "high", "stop_and_adapt"],
            },
        },
    }

    t0 = time.perf_counter()
    resp = await sarvam_request(
        "POST",
        f"{settings.sarvam_v2_base_url}/systemone",
        json_body=payload,
        timeout_s=10.0,
        transport=transport,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    try:
        data = resp.json()
    except ValueError as exc:
        raise SarvamUnavailableError("Sarvam Prism returned invalid JSON.") from exc

    if not isinstance(data, dict):
        raise SarvamUnavailableError("Sarvam Prism returned unexpected payload.")

    answers = data.get("answers") or data.get("decisions") or data.get("questions") or data
    if not isinstance(answers, dict):
        return deterministic_triage_fallback(cleaned)

    def _val(key: str, default: Any) -> Any:
        raw = answers.get(key, default)
        if isinstance(raw, dict):
            return raw.get("value", raw.get("answer", raw.get("label", default)))
        return raw

    pain_val = _val("pain_risk", False)
    pain_bool = bool(pain_val) if isinstance(pain_val, bool) else str(pain_val).lower() in {"yes", "true", "1"}
    domain_val = str(_val("intent_domain", "workout") or "workout").lower()
    urgency_val = str(_val("urgency", "routine") or "routine").lower()

    return {
        "pain_risk": pain_bool,
        "intent_domain": domain_val,
        "urgency": urgency_val,
        "source": "sarvam_prism",
        "latency_ms": latency_ms,
    }
