from __future__ import annotations

import math
import re
import time
from typing import Any

import httpx

from app.core.config import settings
from app.sarvam.client import SarvamUnavailableError, sarvam_request

_ASCII_PAIN_RE = re.compile(
    r"\b(?:pain|hurt|hurts|ache|injury|sharp|pinch|swollen|strain|tear|vali)\b"
)
_SCRIPT_PAIN_KEYWORDS = (
    "வலி",  # Tamil
    "दर्द",  # Hindi
    "నొప్పి",  # Telugu
    "ನೋವು",  # Kannada
    "വേദന",  # Malayalam
    "ব্যথা",  # Bengali
    "दुखणे",  # Marathi
    "वेदना",  # Marathi
)
_NUTRITION_DOMAIN_RE = re.compile(
    r"\b(?:meal|ate|eat|idli|dosa|egg|dinner|lunch|breakfast)\b"
)
_WORKOUT_DOMAIN_RE = re.compile(
    r"\b(?:workout|gym|set|sets|squat|bench|press|row|pain|sore|vali|knee|shoulder|back)\b"
)


def deterministic_triage_fallback(user_text: str) -> dict[str, Any]:
    """Safe offline/manual fallback for safety triage when Sarvam Prism is unavailable."""
    low = (user_text or "").lower()
    has_pain = any(kw in low for kw in _SCRIPT_PAIN_KEYWORDS) or bool(_ASCII_PAIN_RE.search(low))
    if _NUTRITION_DOMAIN_RE.search(low):
        domain = "nutrition"
    elif has_pain or _WORKOUT_DOMAIN_RE.search(low):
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
    raw_text = (user_text or "").strip()
    cleaned = raw_text[:1500]
    if not cleaned:
        return deterministic_triage_fallback("")
    full_tail_pain = (
        len(raw_text) > 1500
        and deterministic_triage_fallback(raw_text[1400:])["pain_risk"]
    )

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
    if not isinstance(answers, dict) or "pain_risk" not in answers:
        return deterministic_triage_fallback(raw_text)

    # Parse real Sarvam Prism (/v2/systemone) response schema:
    # - noul:   {"type": "noul",   "noul": 0.0..1.0}
    # - choice: {"type": "choice", "choice": "<label>", "confidence": 0.0..1.0}
    # - score:  {"type": "score",  "score": float, "legend": {"0": "...", ...}}
    pain_entry = answers["pain_risk"]
    if isinstance(pain_entry, dict) and "noul" in pain_entry:
        raw_noul = pain_entry["noul"]
        if isinstance(raw_noul, bool):
            return deterministic_triage_fallback(raw_text)
        try:
            parsed_prob = float(raw_noul)
            if not math.isfinite(parsed_prob):
                raise ValueError("non-finite noul")
            pain_prob = max(0.0, min(1.0, parsed_prob))
            pain_bool = pain_prob >= 0.5
        except (TypeError, ValueError):
            return deterministic_triage_fallback(raw_text)
    elif isinstance(pain_entry, dict):
        if "value" in pain_entry:
            raw_p = pain_entry["value"]
        elif "answer" in pain_entry:
            raw_p = pain_entry["answer"]
        else:
            return deterministic_triage_fallback(raw_text)
        if isinstance(raw_p, bool):
            pain_bool = raw_p
        elif isinstance(raw_p, (int, float)):
            if not math.isfinite(raw_p):
                return deterministic_triage_fallback(raw_text)
            pain_bool = raw_p > 0.5
        elif isinstance(raw_p, str):
            norm_p = raw_p.strip().lower()
            if norm_p in {"yes", "true", "1"}:
                pain_bool = True
            elif norm_p in {"no", "false", "0"}:
                pain_bool = False
            else:
                return deterministic_triage_fallback(raw_text)
        else:
            return deterministic_triage_fallback(raw_text)
        pain_prob = 1.0 if pain_bool else 0.0
    elif isinstance(pain_entry, bool):
        pain_bool = pain_entry
        pain_prob = 1.0 if pain_bool else 0.0
    elif isinstance(pain_entry, (int, float)):
        if not math.isfinite(pain_entry):
            return deterministic_triage_fallback(raw_text)
        pain_bool = pain_entry > 0.5
        pain_prob = 1.0 if pain_bool else 0.0
    elif isinstance(pain_entry, str):
        norm_p = pain_entry.strip().lower()
        if norm_p in {"yes", "true", "1"}:
            pain_bool = True
        elif norm_p in {"no", "false", "0"}:
            pain_bool = False
        else:
            return deterministic_triage_fallback(raw_text)
        pain_prob = 1.0 if pain_bool else 0.0
    else:
        return deterministic_triage_fallback(raw_text)

    if full_tail_pain and not pain_bool:
        pain_bool = True
        pain_prob = 1.0

    domain_entry = answers.get("intent_domain")
    if isinstance(domain_entry, dict):
        domain_val = str(
            domain_entry.get("choice")
            or domain_entry.get("value")
            or domain_entry.get("label")
            or "workout"
        ).lower()
    else:
        domain_val = str(domain_entry or "workout").lower()

    urgency_entry = answers.get("urgency")
    urgency_score: float | None = None
    if isinstance(urgency_entry, dict) and "score" in urgency_entry:
        raw_score = urgency_entry["score"]
        if isinstance(raw_score, bool):
            return deterministic_triage_fallback(raw_text)
        try:
            parsed_score = float(raw_score)
            if not math.isfinite(parsed_score):
                raise ValueError("non-finite score")
            urgency_score = round(max(0.0, min(4.0, parsed_score)), 2)
        except (TypeError, ValueError):
            return deterministic_triage_fallback(raw_text)
        legend = urgency_entry.get("legend") if isinstance(urgency_entry.get("legend"), dict) else {}
        bucket = str(max(0, min(4, int(round(urgency_score)))))
        urgency_val = str(legend.get(bucket, bucket)).lower()
    elif isinstance(urgency_entry, dict):
        urgency_val = str(
            urgency_entry.get("value") or urgency_entry.get("label") or "routine"
        ).lower()
    else:
        urgency_val = str(urgency_entry or "routine").lower()

    return {
        "pain_risk": pain_bool,
        "pain_probability": round(pain_prob, 3),
        "intent_domain": domain_val,
        "urgency": urgency_val,
        "urgency_score": urgency_score,
        "source": "sarvam_prism",
        "latency_ms": latency_ms,
    }
