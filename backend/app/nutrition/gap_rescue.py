from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.context.events import to_local_date
from app.db.models import Food, FoodNutrient, Profile
from app.nutrition.assessment import (
    MIN_COMPLETE_DAYS_7D,
    PROTOTYPE_REFERENCE_VALUES,
    assess_nutrition_window,
)
from app.nutrition.calculator import ASSESSABLE_NUTRIENTS, NON_ASSESSABLE_NUTRIENTS, user_price_map
from app.nutrition.kitchen import is_food_allowed_for_kitchen, normalize_kitchen_mode
from app.nutrition.recommendations import KNOWN_DIET_TYPES, normalize_diet_type


def _eligible_foods(
    foods: list[Food],
    diet_type: str,
    allergens: list[str],
    *,
    kitchen_mode: str = "full",
    no_fridge: bool = False,
) -> list[Food]:
    diet = normalize_diet_type(diet_type)
    if diet not in KNOWN_DIET_TYPES:
        return []
    km = normalize_kitchen_mode(kitchen_mode)
    nf = bool(no_fridge)
    allergen_set = {a.lower().strip() for a in allergens if a}
    eligible: list[Food] = []
    for f in foods:
        if not is_food_allowed_for_kitchen(f.id, km, nf):
            continue
        raw_tags = json.loads(f.diet_tags_json or "[]")
        tags = {str(t).lower() for t in raw_tags} if isinstance(raw_tags, list) else set()
        if diet == "vegan" and ({"egg", "meat", "dairy"} & tags):
            continue
        if diet == "vegetarian" and ({"egg", "meat"} & tags):
            continue
        if diet == "eggetarian" and "meat" in tags:
            continue
        if allergen_set & tags:
            continue
        eligible.append(f)
    return eligible


def _rank_rescues(
    eligible: list[Food],
    nutrients_by_food: dict[str, dict[str, float | None]],
    price_overrides: dict[str, float],
    code: str,
    *,
    limit: int = 3,
) -> list[dict[str, Any]]:
    ref = PROTOTYPE_REFERENCE_VALUES.get(code, 1.0)
    _, unit = ASSESSABLE_NUTRIENTS[code]
    scored: list[tuple[float, float, float, float, Food]] = []
    for f in eligible:
        val_per_100g = nutrients_by_food.get(f.id, {}).get(code)
        if val_per_100g is None or not math.isfinite(val_per_100g) or val_per_100g <= 0:
            continue
        price = price_overrides.get(f.id, float(f.approx_price_inr))
        if not math.isfinite(price) or price < 0:
            continue
        serving_val = (float(f.grams_per_unit) / 100.0) * float(val_per_100g)
        pct_ref = (serving_val / max(ref, 1e-6)) * 100.0
        value_score = pct_ref / max(price, 1.0)
        scored.append((value_score, serving_val, pct_ref, price, f))

    scored.sort(key=lambda t: (-t[0], -t[1], t[4].id))
    out: list[dict[str, Any]] = []
    for _, serving_val, pct_ref, price, f in scored[:limit]:
        out.append(
            {
                "food_id": f.id,
                "name": f.name,
                "serving_unit": f.serving_unit,
                "grams_per_unit": round(float(f.grams_per_unit), 1),
                "approx_price_inr": round(price, 1),
                "contribution": round(serving_val, 1),
                "unit": unit,
                "pct_of_reference": round(pct_ref),
                "why": f"Adds ~{serving_val:.1f} {unit} ({round(pct_ref)}% of daily ref) for ≈₹{price:.0f}/{f.serving_unit}.",
            }
        )
    return out


def build_gap_rescue(
    db: Session,
    user_id: str,
    *,
    limit_nutrients: int = 3,
    options_per_nutrient: int = 3,
) -> dict[str, Any]:
    """Read-only, honesty-gated micronutrient gap rescue.

    Strictly honors R10 (>=4 complete days and >=80% mass coverage) before claiming any gap.
    Never treats NULL nutrient values as zero and never emits clinical diagnosis language.
    """
    profile = db.get(Profile, user_id)
    diet_type = normalize_diet_type(profile.diet_type if profile else "eggetarian")
    raw_allergens = json.loads(profile.allergens_json or "[]") if profile else []
    allergens = raw_allergens if isinstance(raw_allergens, list) else []
    try:
        standing = json.loads(profile.standing_constraints_json or "{}") if profile else {}
        if not isinstance(standing, dict):
            standing = {}
    except (TypeError, ValueError):
        standing = {}
    kitchen_mode = normalize_kitchen_mode(standing.get("kitchen_mode"))
    no_fridge = bool(standing.get("no_fridge", False))

    today = to_local_date(datetime.now(timezone.utc))
    assess = assess_nutrition_window(db, user_id, end_date=today, days=7)
    complete_days = int(assess["complete_days"])
    gated = complete_days < MIN_COMPLETE_DAYS_7D

    foods = db.scalars(select(Food)).all()
    total_foods = len(foods)
    eligible = _eligible_foods(
        foods, diet_type, allergens, kitchen_mode=kitchen_mode, no_fridge=no_fridge
    )
    price_overrides = user_price_map(db, user_id)

    nutrients_by_food: dict[str, dict[str, float | None]] = {}
    data_counts: dict[str, int] = {k: 0 for k in ASSESSABLE_NUTRIENTS}
    for row in db.scalars(select(FoodNutrient)).all():
        nutrients_by_food.setdefault(row.food_id, {})[row.nutrient_code] = row.per_100g
        if row.nutrient_code in data_counts and row.per_100g is not None:
            data_counts[row.nutrient_code] += 1

    patterns = assess["patterns"]
    gaps: list[dict[str, Any]] = []

    if not gated:
        # Priority: consistently_low first, then below_reference (excluding plain macro calories if micros exist)
        priority_order = ("consistently_low", "below_reference")
        candidates: list[dict[str, Any]] = []
        for target_status in priority_order:
            for code, pat in patterns.items():
                if pat["status"] == target_status and code not in {"carbs_g", "fat_g"}:
                    candidates.append(pat)

        for pat in candidates[:limit_nutrients]:
            code = pat["code"]
            suggestions = _rank_rescues(
                eligible, nutrients_by_food, price_overrides, code, limit=options_per_nutrient
            )
            gaps.append(
                {
                    "code": code,
                    "label": pat["label"],
                    "unit": pat["unit"],
                    "status": pat["status"],
                    "avg_lower_bound": pat["avg_lower_bound"],
                    "reference": pat["reference"],
                    "coverage_pct": pat["avg_coverage_pct"],
                    "foods_with_data": f"{data_counts.get(code, 0)}/{total_foods}",
                    "reason": pat["note"],
                    "suggestions": suggestions,
                }
            )

    # Honest reference examples when gated (never presented as a gap claim!)
    sample_picks: list[dict[str, Any]] = []
    if gated:
        for sample_code in ("protein_g", "iron_mg", "calcium_mg"):
            label, unit = ASSESSABLE_NUTRIENTS[sample_code]
            sample_picks.append(
                {
                    "code": sample_code,
                    "label": label,
                    "unit": unit,
                    "foods_with_data": f"{data_counts.get(sample_code, 0)}/{total_foods}",
                    "suggestions": _rank_rescues(
                        eligible, nutrients_by_food, price_overrides, sample_code, limit=2
                    ),
                }
            )

    return {
        "gated": gated,
        "complete_days": complete_days,
        "min_complete_days": MIN_COMPLETE_DAYS_7D,
        "diet_type": diet_type,
        "allergens": allergens,
        "kitchen_mode": kitchen_mode,
        "no_fridge": no_fridge,
        "total_foods": total_foods,
        "gaps": gaps,
        "sample_picks": sample_picks,
        "non_assessable": list(NON_ASSESSABLE_NUTRIENTS),
        "disclaimer": "Estimates from logged food entries only — not blood levels or a medical diagnosis.",
    }
