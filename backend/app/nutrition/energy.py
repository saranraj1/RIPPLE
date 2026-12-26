from __future__ import annotations

import math
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Profile
from app.nutrition.calculator import calculate_day_nutrition

ACTIVITY_MULTIPLIERS: dict[str, tuple[str, float]] = {
    "sedentary": ("Sedentary (desk/study, minimal exercise)", 1.2),
    "light": ("Light (1–3 sessions/week)", 1.375),
    "moderate": ("Moderate (3–5 sessions/week)", 1.55),
    "active": ("Active (6–7 sessions/week)", 1.725),
}

# Asian-Indian consensus BMI cutoffs (Misra et al. / MoHFW India)
def classify_bmi_indian(bmi: float) -> dict[str, str]:
    if bmi < 18.5:
        return {"category": "Underweight", "tone": "warn"}
    if bmi < 23.0:
        return {"category": "Normal (Asian-Indian)", "tone": "good"}
    if bmi < 25.0:
        return {"category": "Overweight (Asian-Indian)", "tone": "warn"}
    return {"category": "Obese range (Asian-Indian)", "tone": "alert"}


def _mifflin_st_jeor_range(weight_kg: float, height_cm: float, age: int) -> dict[str, float]:
    """Mifflin-St Jeor equation (1990).

    Because Profile does not store biological sex, return both reference equations
    and their midpoint honestly rather than silently assuming one.
    """
    base = 10.0 * weight_kg + 6.25 * height_cm - 5.0 * float(age)
    female = round(base - 161.0)
    male = round(base + 5.0)
    midpoint = round((female + male) / 2.0)
    return {"low": female, "high": male, "midpoint": midpoint}


def calculate_energy_metrics(
    db: Session,
    user_id: str,
    date_str: str,
    *,
    activity: str = "moderate",
) -> dict[str, Any]:
    """Compute honest BMI, BMR range, TDEE, goal calorie targets, and logged kcal intake.

    Strictly honors NULL != 0 when profile metrics or food macros are missing.
    """
    profile = db.get(Profile, user_id)
    day_calc = calculate_day_nutrition(db, user_id, date_str)

    # Today's logged kcal strictly from known macros (P*4 + C*4 + F*9)
    p = day_calc["nutrients"].get("protein_g", {}).get("lower_bound")
    c = day_calc["nutrients"].get("carbs_g", {}).get("lower_bound")
    f = day_calc["nutrients"].get("fat_g", {}).get("lower_bound")
    logged_kcal: int | None = None
    if p is not None and c is not None and f is not None:
        logged_kcal = round(float(p) * 4.0 + float(c) * 4.0 + float(f) * 9.0)

    act_key = activity if activity in ACTIVITY_MULTIPLIERS else "moderate"
    act_label, multiplier = ACTIVITY_MULTIPLIERS[act_key]

    age = profile.age if profile else None
    height_cm = profile.height_cm if profile else None
    weight_kg = profile.weight_kg if profile else None
    goal = (profile.goal if profile else "muscle_gain") or "muscle_gain"
    norm_goal = goal.lower().strip()
    if norm_goal in {"fat_loss", "weight_loss", "cut", "cutting"}:
        active_key = "fat_loss"
    elif norm_goal in {"muscle_gain", "bulk", "hypertrophy", "strength"}:
        active_key = "muscle_gain"
    else:
        active_key = "maintenance"

    has_body = (
        age is not None
        and height_cm is not None
        and weight_kg is not None
        and math.isfinite(height_cm)
        and math.isfinite(weight_kg)
        and height_cm > 50
        and weight_kg > 20
        and age >= 14
    )

    if not has_body:
        return {
            "has_metrics": False,
            "profile": {
                "age": age,
                "height_cm": height_cm,
                "weight_kg": weight_kg,
                "goal": goal,
                "activity": act_key,
                "activity_label": act_label,
            },
            "bmi": None,
            "bmr": None,
            "tdee": None,
            "targets": None,
            "active_goal": active_key,
            "active_target_kcal": None,
            "logged_kcal": logged_kcal,
            "remaining_kcal": None,
            "macros_logged": {"protein_g": p, "carbs_g": c, "fat_g": f},
            "note": "Add age, height, and weight to compute BMI, BMR, and daily calorie targets.",
            "disclaimer": "Estimates only (Mifflin-St Jeor + Asian-Indian BMI cutoffs) — not a medical assessment.",
        }

    assert age is not None and height_cm is not None and weight_kg is not None
    height_m = height_cm / 100.0
    bmi_val = round(weight_kg / (height_m * height_m), 1)
    bmi_cls = classify_bmi_indian(bmi_val)

    bmr = _mifflin_st_jeor_range(weight_kg, height_cm, age)
    tdee_low = round(bmr["low"] * multiplier)
    tdee_high = round(bmr["high"] * multiplier)
    tdee_mid = round(bmr["midpoint"] * multiplier)

    fat_loss_kcal = max(1200, tdee_mid - 400)
    maintenance_kcal = tdee_mid
    muscle_gain_kcal = tdee_mid + 300

    targets = {
        "fat_loss": {
            "label": "Fat loss",
            "kcal": fat_loss_kcal,
            "delta": "-400 kcal",
            "note": "Gentle deficit to lose fat while preserving muscle.",
        },
        "maintenance": {
            "label": "Maintenance",
            "kcal": maintenance_kcal,
            "delta": "0 kcal",
            "note": "Maintain current weight and support recovery.",
        },
        "muscle_gain": {
            "label": "Muscle gain",
            "kcal": muscle_gain_kcal,
            "delta": "+300 kcal",
            "note": "Lean surplus for strength & hypertrophy.",
        },
    }

    active_target = targets[active_key]["kcal"]
    remaining = (active_target - logged_kcal) if logged_kcal is not None else None

    return {
        "has_metrics": True,
        "profile": {
            "age": int(age),
            "height_cm": round(float(height_cm), 1),
            "weight_kg": round(float(weight_kg), 1),
            "goal": active_key,
            "activity": act_key,
            "activity_label": act_label,
        },
        "bmi": {
            "value": bmi_val,
            "category": bmi_cls["category"],
            "tone": bmi_cls["tone"],
            "note": "Screening ratio (Asian-Indian cutoffs: 18.5–22.9 normal) — does not distinguish muscle from fat.",
        },
        "bmr": {
            **bmr,
            "equation": "Mifflin-St Jeor (sex-neutral range + midpoint)",
        },
        "tdee": {
            "low": tdee_low,
            "high": tdee_high,
            "midpoint": tdee_mid,
            "multiplier": multiplier,
            "activity_label": act_label,
        },
        "targets": targets,
        "active_goal": active_key,
        "active_target_kcal": active_target,
        "logged_kcal": logged_kcal,
        "remaining_kcal": remaining,
        "macros_logged": {"protein_g": p, "carbs_g": c, "fat_g": f},
        "disclaimer": "Estimates only (Mifflin-St Jeor + Asian-Indian BMI cutoffs) — not a medical assessment.",
    }
