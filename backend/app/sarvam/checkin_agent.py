from __future__ import annotations

import logging
from typing import Any, Literal

from app.core.config import settings
from app.core.languages import normalize_language_code
from app.sarvam.client import SarvamError
from app.sarvam.prism import deterministic_triage_fallback, triage_input_with_prism
from app.sarvam.translate import translate_text

logger = logging.getLogger(__name__)

CheckInStep = Literal["readiness", "safety", "constraints", "done"]

STEP_PROMPTS_EN: dict[str, str] = {
    "readiness": (
        "Hey! Quick daily check-in. How many hours did you sleep last night, "
        "and how is your energy today?"
    ),
    "safety": (
        "Got it. Any joint pain, sharp pinching, or sore muscles I should protect today?"
    ),
    "constraints": (
        "Final question: is the gym open or are you doing a home workout today, "
        "how many minutes do you have, and what is your dinner budget?"
    ),
    "done": (
        "All set! I've pulled everything together for your review. "
        "Tap Review & Confirm on screen — nothing changes until you approve."
    ),
}

STEP_ORDER: list[CheckInStep] = ["readiness", "safety", "constraints", "done"]


def next_checkin_step(current: CheckInStep) -> CheckInStep:
    if current == "readiness":
        return "safety"
    if current == "safety":
        return "constraints"
    return "done"


async def localize_reply(english_text: str, language_code: str) -> tuple[str, bool]:
    """Translate agent reply using Sarvam Mayura when live and non-English."""
    lang = normalize_language_code(language_code)
    if lang == "en-IN" or settings.sarvam_mode() != "live":
        return english_text, False
    return await translate_text(
        english_text,
        source_language_code="en-IN",
        target_language_code=lang,
    )


async def run_checkin_turn(
    step: CheckInStep,
    user_text: str | None,
    *,
    language_code: str = "en-IN",
    has_consent: bool = False,
) -> dict[str, Any]:
    """Deterministic 3-turn check-in call state machine.

    Uses Sarvam Prism for advisory pain/intent triage (with deterministic fallback)
    and Mayura Translate for non-English replies. Never mutates DB state directly.
    """
    lang = normalize_language_code(language_code)
    cleaned = (user_text or "").strip()[:800]

    # Opening greeting (no user utterance yet)
    if not cleaned:
        reply_en = STEP_PROMPTS_EN[step if step in STEP_PROMPTS_EN else "readiness"]
        reply, translated = await localize_reply(reply_en, lang)
        return {
            "step": step,
            "next_step": step,
            "agent_reply": reply,
            "agent_reply_en": reply_en,
            "language_code": lang,
            "translated": translated,
            "triage": None,
            "done": step == "done",
        }

    # Advisory safety triage via Sarvam Prism (falls back deterministically)
    if settings.sarvam_mode() == "live" and has_consent:
        try:
            triage = await triage_input_with_prism(cleaned)
        except (SarvamError, ValueError, TypeError) as exc:
            logger.warning("Check-in Prism triage failed (%s); using deterministic fallback.", type(exc).__name__)
            triage = deterministic_triage_fallback(cleaned)
    else:
        triage = deterministic_triage_fallback(cleaned)

    nxt = next_checkin_step(step)
    pain_detected = bool(triage.get("pain_risk"))

    if nxt == "done":
        reply_en = (
            "Got it — I noted the pain signal for your review. " + STEP_PROMPTS_EN["done"]
            if pain_detected
            else STEP_PROMPTS_EN["done"]
        )
    elif pain_detected:
        if nxt == "safety":
            reply_en = (
                "Thanks for flagging that pain early — I will include it for safety review "
                "so risky moves are excluded. Any other sore spots or injuries?"
            )
        else:
            reply_en = (
                "Noted — I will flag that pain for conservative safety review. "
                + STEP_PROMPTS_EN[nxt]
            )
    else:
        reply_en = STEP_PROMPTS_EN[nxt]

    reply, translated = await localize_reply(reply_en, lang)
    return {
        "step": step,
        "next_step": nxt,
        "agent_reply": reply,
        "agent_reply_en": reply_en,
        "language_code": lang,
        "translated": translated,
        "triage": triage,
        "done": nxt == "done",
    }


def combine_checkin_transcript(turns: list[str]) -> str:
    """Combine user utterances from the check-in call into one bounded transcript."""
    parts = [t.strip() for t in turns if isinstance(t, str) and t.strip()]
    return ". ".join(parts)[:2000]
