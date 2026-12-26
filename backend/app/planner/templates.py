from __future__ import annotations

import re
from typing import Any


def tts_text_normalizer(text: str) -> str:
    """Make symbols/units TTS-friendly for Bulbul v3 Tamil/Tanglish speech."""
    s = re.sub(r"₹\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)", r"\1 rupees", text)
    s = re.sub(r"(\d+)\s*[×x]\s*(\d+)", r"\1 sets of \2 reps", s)
    s = re.sub(r"\bmins?\b", "minutes", s, flags=re.IGNORECASE)
    return s.strip()


def build_tamil_summary(
    diff: dict[str, Any],
    readiness_level: str,
    plan: dict[str, Any] | None = None,
) -> str:
    """Build a natural, informative Tanglish/Tamil spoken summary for EVERY plan state."""
    w_dur = diff.get("workout_duration_min", {})
    d_price = diff.get("dinner_price_inr", {})
    parts = [f"இன்னைக்கு readiness {readiness_level}."]

    workout = (plan or {}).get("workout", {})
    dinner = (plan or {}).get("dinner", {})
    constraints = (plan or {}).get("constraints", {})

    # Safety exclusion (R8)
    excluded_pain = workout.get("excluded_by_pain") or []
    pain_regions = workout.get("pain_regions") or []
    if excluded_pain:
        region_txt = ", ".join(str(r) for r in pain_regions) or "pain"
        parts.append(f"{region_txt} safety-க்காக {len(excluded_pain)} risky exercises remove பண்ணிருக்கோம்.")

    # Gym closed swap (R3)
    if constraints and not constraints.get("gym_ok", True):
        parts.append("Gym close, அதனால home workout plan பண்ணிருக்கோம்.")

    # Workout duration (diff when changed, concrete summary otherwise)
    w_from = w_dur.get("from")
    w_to = w_dur.get("to")
    n_ex = len(workout.get("items") or [])
    if w_from is not None and w_to is not None and round(float(w_from)) != round(float(w_to)):
        parts.append(f"Workout {round(float(w_from))} minutes-ல இருந்து {round(float(w_to))} minutes-ஆ மாத்திருக்கோம்.")
    elif w_to is not None and n_ex > 0:
        ex_word = "exercise" if n_ex == 1 else "exercises"
        parts.append(f"Workout {round(float(w_to))} minutes, {n_ex} {ex_word}.")

    # Dinner cost & items (diff when changed, concrete summary otherwise; handle shortfall honestly)
    d_from = d_price.get("from")
    d_to = d_price.get("to")
    dinner_items = dinner.get("items") or []
    dinner_names = [str(i.get("name", "")) for i in dinner_items[:2] if i.get("name")]
    if dinner.get("budget_shortfall") and not dinner_items:
        budget = dinner.get("budget_inr")
        b_txt = f"₹{round(float(budget))}" if budget is not None else "இந்த budget"
        parts.append(f"{b_txt}-க்குள்ள dinner match ஆகல; budget கொஞ்சம் adjust பண்ணலாம்.")
    elif (d_from is not None and d_to is not None and round(float(d_from)) != round(float(d_to))) or diff.get("dinner_changed"):
        item_txt = f" ({', '.join(dinner_names)})" if dinner_names else ""
        if d_to is not None:
            parts.append(f"Dinner {round(float(d_to))} rupees-க்குள்ள மாத்திருக்கோம்{item_txt}.")
        else:
            parts.append(f"Dinner மாத்திருக்கோம்{item_txt}.")
    elif d_to is not None:
        item_txt = f" ({', '.join(dinner_names)})" if dinner_names else ""
        parts.append(f"Dinner {round(float(d_to))} rupees{item_txt}.")

    return " ".join(parts)
