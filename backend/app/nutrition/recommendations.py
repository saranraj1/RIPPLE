from __future__ import annotations

import json
import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Food, FoodNutrient
from app.nutrition.assessment import PROTOTYPE_REFERENCE_VALUES

BREAKFAST_ONLY_FOR_DINNER = {
    "oats_porridge",
    "tea_milk",
    "banana",
    "apple",
    "orange",
    "poha",
    "chutney_coconut",
    "chutney_tomato",
}
KNOWN_DIET_TYPES = {"vegan", "vegetarian", "eggetarian", "non_veg", "omnivore"}


def suggest_budget_meals(
    db: Session,
    *,
    budget_inr: float,
    diet_type: str = "eggetarian",
    allergens: list[str] | None = None,
    priority_nutrients: list[str] | None = None,
    meal_slot: str = "dinner",
) -> dict[str, Any]:
    """Deterministic budget- and diet-filtered dinner combination ranker."""
    diet = (diet_type or "").lower().strip()
    allergen_set = {a.lower().strip() for a in (allergens or []) if a}
    priorities = priority_nutrients or ["protein_g"]

    if not math.isfinite(budget_inr) or budget_inr <= 0:
        return {
            "items": [],
            "approx_price_inr": 0.0,
            "budget_inr": 0.0 if not math.isfinite(budget_inr) else round(budget_inr, 1),
            "budget_shortfall": True,
            "incomplete_macros": False,
            "macros": {"kcal": None, "protein_g": None, "carbs_g": None, "fat_g": None},
            "price_note": "Budget must be a positive finite amount.",
        }

    unknown_diet = diet not in KNOWN_DIET_TYPES

    foods = db.scalars(select(Food)).all()
    nutrients: dict[str, dict[str, float | None]] = {}
    for row in db.scalars(select(FoodNutrient)).all():
        nutrients.setdefault(row.food_id, {})[row.nutrient_code] = row.per_100g

    eligible: list[Food] = []
    if diet in KNOWN_DIET_TYPES:
        for f in foods:
            if meal_slot == "dinner" and f.id in BREAKFAST_ONLY_FOR_DINNER:
                continue
            tags = {t.lower() for t in json.loads(f.diet_tags_json or "[]")}
            if diet == "vegan" and ({"egg", "meat", "dairy"} & tags):
                continue
            if diet == "vegetarian" and ({"egg", "meat"} & tags):
                continue
            if diet == "eggetarian" and "meat" in tags:
                continue
            if allergen_set & tags:
                continue
            if f.category in {"tiffin", "rice_cereal", "legume", "dairy", "egg", "hostel_meal", "meat_fish"}:
                eligible.append(f)

    def _score_food(food: Food) -> float:
        nmap = nutrients.get(food.id, {})
        score = 0.0
        for code in priorities:
            val = nmap.get(code)
            if val is not None:
                serving_val = (food.grams_per_unit / 100.0) * val
                ref = PROTOTYPE_REFERENCE_VALUES.get(code, 1.0)
                normalized_pct = serving_val / max(ref, 1e-6)
                score += normalized_pct / max(food.approx_price_inr, 1.0)
        return score

    ranked = sorted(eligible, key=lambda f: (-_score_food(f), f.id))

    chosen: list[dict[str, Any]] = []
    total_cost = 0.0
    total_protein = 0.0
    total_carbs = 0.0
    total_fat = 0.0
    total_kcal = 0.0
    protein_known = False
    carbs_known = False
    fat_known = False
    incomplete_macros = False
    dairy_count = 0
    solid_main_count = 0

    def _add_food(f: Food) -> None:
        nonlocal total_cost, total_protein, total_carbs, total_fat, total_kcal
        nonlocal protein_known, carbs_known, fat_known, incomplete_macros
        nonlocal dairy_count, solid_main_count
        nmap = nutrients.get(f.id, {})
        g = f.grams_per_unit
        p_raw = nmap.get("protein_g")
        c_raw = nmap.get("carbs_g")
        fat_raw = nmap.get("fat_g")
        if p_raw is None or c_raw is None or fat_raw is None:
            incomplete_macros = True
        p = (p_raw * g) / 100.0 if p_raw is not None else None
        c = (c_raw * g) / 100.0 if c_raw is not None else None
        fat = (fat_raw * g) / 100.0 if fat_raw is not None else None
        if p is not None:
            total_protein += p
            protein_known = True
        if c is not None:
            total_carbs += c
            carbs_known = True
        if fat is not None:
            total_fat += fat
            fat_known = True
        kcal = (p or 0.0) * 4 + (c or 0.0) * 4 + (fat or 0.0) * 9
        chosen.append(
            {
                "food_id": f.id,
                "name": f.name,
                "qty": 1,
                "unit": f.serving_unit,
                "approx_price_inr": round(f.approx_price_inr, 1),
                "protein_g": round(p, 1) if p is not None else None,
            }
        )
        total_cost += f.approx_price_inr
        total_kcal += kcal
        if f.category == "dairy":
            dairy_count += 1
        else:
            solid_main_count += 1

    # Pass 1: pick up to 2 solid main items (egg/legume/tiffin/hostel_meal/meat_fish) so dinner is a real meal
    for f in ranked:
        if solid_main_count >= 2 or len(chosen) >= 3:
            break
        if f.category == "dairy":
            continue
        if total_cost + f.approx_price_inr > budget_inr:
            continue
        _add_food(f)

    # Pass 2: fill remaining slot(s) with best affordable option (at most 1 dairy/drink side)
    for f in ranked:
        if len(chosen) >= 3:
            break
        if any(c["food_id"] == f.id for c in chosen):
            continue
        if f.category == "dairy" and dairy_count >= 1:
            continue
        if total_cost + f.approx_price_inr > budget_inr:
            continue
        _add_food(f)

    shortfall = total_cost == 0.0 or total_cost > budget_inr
    all_macros_known = protein_known and carbs_known and fat_known and not incomplete_macros
    price_note = (
        f"Unrecognized diet_type '{diet_type}' — no meals matched."
        if unknown_diet
        else "Approximate price — user editable."
    )
    return {
        "items": chosen,
        "approx_price_inr": round(total_cost, 1),
        "budget_inr": round(budget_inr, 1),
        "budget_shortfall": shortfall,
        "incomplete_macros": incomplete_macros,
        "unknown_diet_type": unknown_diet,
        "macros": {
            "kcal": round(total_kcal) if all_macros_known else None,
            "protein_g": round(total_protein, 1) if protein_known else None,
            "carbs_g": round(total_carbs, 1) if carbs_known else None,
            "fat_g": round(total_fat, 1) if fat_known else None,
        },
        "price_note": price_note,
    }
