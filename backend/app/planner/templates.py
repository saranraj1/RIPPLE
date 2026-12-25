from __future__ import annotations

import re
from typing import Any


def tts_text_normalizer(text: str) -> str:
    """Make symbols/units TTS-friendly for Bulbul v3 Tamil/Tanglish speech (max 2,500 chars)."""
    s = re.sub(r"₹\s*(\d+)", r"\1 rupees", text)
    s = re.sub(r"(\d+)\s*[×x]\s*(\d+)", r"\1 sets of \2 reps", s)
    s = re.sub(r"\bmin\b", "minutes", s)
    return s.strip()[:2500]


def build_tamil_summary(diff: dict[str, Any], readiness_level: str) -> str:
    w_dur = diff.get("workout_duration_min", {})
    d_price = diff.get("dinner_price_inr", {})
    parts = [f"இன்னைக்கு readiness {readiness_level}."]
    if w_dur.get("from") != w_dur.get("to"):
        parts.append(f"Workout {w_dur.get('from')} minutes-ல இருந்து {w_dur.get('to')} minutes-ஆ மாத்திருக்கோம்.")
    if d_price.get("from") != d_price.get("to"):
        parts.append(f"Dinner budget {d_price.get('to')} rupees-க்குள்ள plan பண்ணிருக்கோம்.")
    return " ".join(parts)
