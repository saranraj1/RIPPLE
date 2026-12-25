from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.context.events import to_local_date
from app.db.models import DayStatus
from app.nutrition.calculator import (
    ASSESSABLE_NUTRIENTS,
    NON_ASSESSABLE_NUTRIENTS,
    calculate_day_nutrition,
)

# Prototype engineering assumptions (not clinical standards)
MIN_COMPLETE_DAYS_7D = 4
MIN_MASS_COVERAGE_PCT = 80.0
LOW_RATIO_THRESHOLD = 0.75

# ICMR-NIN 2020 RDAs for adult Indian male (65 kg reference, sedentary).
# Note: protein_g is set to 60.0 g prototype goal (+6 g above 54.0 g sedentary RDA) for muscle-gain persona.
PROTOTYPE_REFERENCE_VALUES: dict[str, float] = {
    "protein_g": 60.0,  # ICMR-NIN 2020 sedentary RDA is 54.0 g/day (0.83 g/kg x 65 kg)
    "carbs_g": 250.0,
    "fat_g": 60.0,
    "fibre_g": 30.0,
    "iron_mg": 19.0,
    "calcium_mg": 1000.0,
    "zinc_mg": 17.0,
    "magnesium_mg": 440.0,
    "potassium_mg": 3500.0,
    "vit_c_mg": 80.0,
    "vit_a_mcg": 1000.0,
    "folate_mcg": 300.0,
}


def assess_nutrition_window(
    db: Session,
    user_id: str,
    *,
    end_date: date | None = None,
    days: int = 7,
) -> dict[str, Any]:
    """7-day honest intake pattern assessment.

    Incomplete days are NEVER counted as zero-intake days.
    Never emits clinical diagnosis language.
    """
    end = end_date or to_local_date(datetime.now(timezone.utc))
    date_list = [(end - timedelta(days=offset)).isoformat() for offset in range(days - 1, -1, -1)]

    day_summaries = []
    complete_days_data = []
    for d_str in date_list:
        ds = db.get(DayStatus, (user_id, d_str))
        is_complete = bool(ds.is_complete) if ds is not None else False
        calc = calculate_day_nutrition(db, user_id, d_str)
        day_summaries.append(
            {
                "date": d_str,
                "label": date.fromisoformat(d_str).strftime("%a"),
                "is_complete": is_complete,
                "logged_item_count": calc["logged_item_count"],
                "approx_cost_inr": calc["approx_cost_inr"],
            }
        )
        if is_complete:
            complete_days_data.append(calc)

    complete_count = len(complete_days_data)
    patterns: dict[str, dict[str, Any]] = {}

    for code, (label, unit) in ASSESSABLE_NUTRIENTS.items():
        ref = PROTOTYPE_REFERENCE_VALUES[code]
        if complete_count < MIN_COMPLETE_DAYS_7D:
            patterns[code] = {
                "code": code,
                "label": label,
                "unit": unit,
                "status": "insufficient_logging",
                "avg_lower_bound": None,
                "avg_coverage_pct": 0.0,
                "reference": ref,
                "note": f"Only {complete_count} of {days} days marked complete (minimum {MIN_COMPLETE_DAYS_7D}).",
            }
            continue

        avg_cov = sum(d["nutrients"][code]["coverage_pct"] for d in complete_days_data) / complete_count
        vals = [
            d["nutrients"][code]["lower_bound"]
            for d in complete_days_data
            if d["nutrients"][code]["lower_bound"] is not None
            and d["nutrients"][code]["coverage_pct"] >= MIN_MASS_COVERAGE_PCT
        ]
        avg_val = (sum(vals) / len(vals)) if vals else None

        if avg_cov < MIN_MASS_COVERAGE_PCT or len(vals) < MIN_COMPLETE_DAYS_7D or avg_val is None:
            status = "insufficient_data"
            note = (
                f"Average food mass coverage is {avg_cov:.0f}% "
                f"({len(vals)}/{MIN_COMPLETE_DAYS_7D} days at >= {MIN_MASS_COVERAGE_PCT:.0f}% coverage)."
            )
        else:
            ratio = avg_val / ref
            if ratio >= 1.0:
                status = "on_track"
                note = f"Logged intake averaged {avg_val:.1f} {unit} ({ratio * 100:.0f}% of prototype reference)."
            elif ratio >= LOW_RATIO_THRESHOLD:
                status = "below_reference"
                note = f"Logged intake averaged {avg_val:.1f} {unit} ({ratio * 100:.0f}% of prototype reference)."
            else:
                status = "consistently_low"
                note = f"Logged intake averaged {avg_val:.1f} {unit} ({ratio * 100:.0f}% of prototype reference)."

        patterns[code] = {
            "code": code,
            "label": label,
            "unit": unit,
            "status": status,
            "avg_lower_bound": round(avg_val, 1) if avg_val is not None else None,
            "avg_coverage_pct": round(avg_cov, 1),
            "days_with_data": len(vals),
            "reference": ref,
            "note": note,
        }

    return {
        "days": days,
        "complete_days": complete_count,
        "day_completeness": day_summaries,
        "patterns": patterns,
        "non_assessable": list(NON_ASSESSABLE_NUTRIENTS),
        "disclaimer": "Describes recorded food logs, not blood levels or a medical diagnosis.",
    }
