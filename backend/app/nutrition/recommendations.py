from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Food, FoodNutrient


BREAKFAST_ONLY_FOR_DINNER = {"oats_porridge", "tea_milk", "banana", "apple", "orange", "poha"}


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
    allergen_set = {a.lower() for a in (allergens or [])}
    priorities = priority_nutrients or ["protein_g"]

    foods = db.scalars(select(Food)).all()
    nutrients: dict[str, dict[str, float | None]] = {}
    for row in db.scalars(select(FoodNutrient)).all():
        nutrients.setdefault(row.food_id, {})[row.nutrient_code] = row.per_100g

    eligible: list[Food] = []
    for f in foods:
        if meal_slot == "dinner" and f.id in BREAKFAST_ONLY_FOR_DINNER:
            continue
        tags = {t.lower() for t in json.loads(f.diet_tags_json or "[]")}
        if diet_type == "vegan" and ({"egg", "meat", "dairy"} & tags):
            continue
        if diet_type == "vegetarian" and ({"egg", "meat"} & tags):
            continue
        if diet_type == "eggetarian" and "meat" in tags:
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
                score += serving_val / max(food.approx_price_inr, 1.0)
        return score

    ranked = sorted(eligible, key=_score_food, reverse=True)

    chosen: list[dict[str, Any]] = []
    total_cost = 0.0
    total_protein = 0.0
    total_carbs = 0.0
    total_fat = 0.0
    total_kcal = 0.0
    dairy_count = 0
    solid_main_count = 0

    def _add_food(f: Food) -> None:
        nonlocal total_cost, total_protein, total_carbs, total_fat, total_kcal, dairy_count, solid_main_count
        nmap = nutrients.get(f.id, {})
        g = f.grams_per_unit
        p = ((nmap.get("protein_g") or 0.0) * g) / 100.0
        c = ((nmap.get("carbs_g") or 0.0) * g) / 100.0
        fat = ((nmap.get("fat_g") or 0.0) * g) / 100.0
        kcal = p * 4 + c * 4 + fat * 9
        chosen.append(
            {
                "food_id": f.id,
                "name": f.name,
                "qty": 1,
                "unit": f.serving_unit,
                "approx_price_inr": round(f.approx_price_inr, 1),
                "protein_g": round(p, 1),
            }
        )
        total_cost += f.approx_price_inr
        total_protein += p
        total_carbs += c
        total_fat += fat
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
    return {
        "items": chosen,
        "approx_price_inr": round(total_cost, 1),
        "budget_inr": round(budget_inr, 1),
        "budget_shortfall": shortfall,
        "macros": {
            "kcal": round(total_kcal),
            "protein_g": round(total_protein, 1),
            "carbs_g": round(total_carbs, 1),
            "fat_g": round(total_fat, 1),
        },
        "price_note": "Approximate price — user editable.",
    }
