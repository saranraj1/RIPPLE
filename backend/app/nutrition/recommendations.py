from __future__ import annotations

import json
import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Food, FoodNutrient
from app.nutrition.assessment import PROTOTYPE_REFERENCE_VALUES
from app.nutrition.calculator import user_price_map
from app.nutrition.kitchen import (
    build_hostel_prep_steps,
    is_food_allowed_for_kitchen,
    normalize_kitchen_mode,
)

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


def normalize_diet_type(diet: str | None) -> str:
    d = (diet or "").strip().lower()
    if d == "veg":
        return "vegetarian"
    return d


DEFAULT_DAILY_BUDGET_INR = 180.0
DEFAULT_BREAKFAST_BUDGET_INR = 45.0
DEFAULT_LUNCH_BUDGET_INR = 65.0
DEFAULT_DINNER_SLOT_BUDGET_INR = 70.0

SLOT_CATEGORIES: dict[str, set[str]] = {
    "breakfast": {"tiffin", "dairy", "egg", "fruit", "nuts_seeds"},
    "lunch": {"hostel_meal", "rice_cereal", "legume", "meat_fish", "egg", "tiffin", "vegetable"},
    "dinner": {"tiffin", "rice_cereal", "legume", "dairy", "egg", "hostel_meal", "meat_fish", "vegetable"},
}


def suggest_budget_meals(
    db: Session,
    *,
    budget_inr: float,
    diet_type: str = "eggetarian",
    allergens: list[str] | None = None,
    priority_nutrients: list[str] | None = None,
    meal_slot: str = "dinner",
    exclude_ids: set[str] | None = None,
    user_id: str | None = None,
    kitchen_mode: str = "full",
    no_fridge: bool = False,
) -> dict[str, Any]:
    """Deterministic budget- and diet-filtered meal combination ranker."""
    diet = normalize_diet_type(diet_type)
    km = normalize_kitchen_mode(kitchen_mode)
    nf = bool(no_fridge)
    kitchen_note: str | None = (
        "No safe low-cost meat option without a stove/fridge — using best eggs & legumes instead."
        if diet == "non_veg" and (km in {"none", "kettle"} or nf)
        else None
    )
    allergen_set = {a.lower().strip() for a in (allergens or []) if a}
    priorities = priority_nutrients or ["protein_g"]
    excluded = exclude_ids or set()
    price_overrides = user_price_map(db, user_id) if user_id else {}

    def _price(food: Food) -> float:
        return price_overrides.get(food.id, float(food.approx_price_inr))

    if not math.isfinite(budget_inr) or budget_inr <= 0:
        return {
            "items": [],
            "approx_price_inr": 0.0,
            "budget_inr": 0.0 if not math.isfinite(budget_inr) else round(budget_inr, 1),
            "budget_shortfall": True,
            "incomplete_macros": False,
            "macros": {"kcal": None, "protein_g": None, "carbs_g": None, "fat_g": None},
            "price_note": "Budget must be a positive finite amount.",
            "prep_steps": [],
            "kitchen_mode": km,
            "no_fridge": nf,
            "kitchen_note": kitchen_note,
        }

    unknown_diet = diet not in KNOWN_DIET_TYPES

    foods = db.scalars(select(Food)).all()
    nutrients: dict[str, dict[str, float | None]] = {}
    for row in db.scalars(select(FoodNutrient)).all():
        nutrients.setdefault(row.food_id, {})[row.nutrient_code] = row.per_100g

    allowed_categories = SLOT_CATEGORIES.get(meal_slot, SLOT_CATEGORIES["dinner"])
    eligible: list[Food] = []
    if diet in KNOWN_DIET_TYPES:
        for f in foods:
            if f.id in excluded:
                continue
            if not is_food_allowed_for_kitchen(f.id, km, nf):
                continue
            p_val = _price(f) if f.approx_price_inr is not None or f.id in price_overrides else None
            if p_val is None or not math.isfinite(p_val) or p_val < 0:
                continue
            if meal_slot == "dinner" and f.id in BREAKFAST_ONLY_FOR_DINNER:
                continue
            tags = {t.lower().strip() for t in json.loads(f.diet_tags_json or "[]") if isinstance(t, str) and t.strip()}
            if diet == "vegan" and ({"egg", "meat", "dairy"} & tags):
                continue
            if diet == "vegetarian" and ({"egg", "meat"} & tags):
                continue
            if diet == "eggetarian" and "meat" in tags:
                continue
            if allergen_set & tags:
                continue
            if f.category in allowed_categories or (
                meal_slot == "breakfast"
                and f.id in {"oats_porridge", "poha", "masala_oats", "sattu_drink", "puffed_rice"}
            ):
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
                score += normalized_pct / max(_price(food), 1.0)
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
    protein_all_known = True
    carbs_all_known = True
    fat_all_known = True
    incomplete_macros = False
    dairy_count = 0
    solid_main_count = 0

    def _add_food(f: Food) -> None:
        nonlocal total_cost, total_protein, total_carbs, total_fat, total_kcal
        nonlocal protein_known, carbs_known, fat_known, incomplete_macros
        nonlocal protein_all_known, carbs_all_known, fat_all_known
        nonlocal dairy_count, solid_main_count
        nmap = nutrients.get(f.id, {})
        g = f.grams_per_unit
        p_raw = nmap.get("protein_g")
        c_raw = nmap.get("carbs_g")
        fat_raw = nmap.get("fat_g")
        if p_raw is None:
            protein_all_known = False
        if c_raw is None:
            carbs_all_known = False
        if fat_raw is None:
            fat_all_known = False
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
        price = _price(f)
        chosen.append(
            {
                "food_id": f.id,
                "name": f.name,
                "qty": 1,
                "unit": f.serving_unit,
                "approx_price_inr": round(price, 1),
                "protein_g": round(p, 1) if p is not None else None,
            }
        )
        total_cost += price
        total_kcal += kcal
        if f.category == "dairy":
            dairy_count += 1
        else:
            solid_main_count += 1

    # Pass 0: Pick one diet-authentic anchor item when affordable within budget_inr
    # so switching diet preference (vegan / vegetarian / eggetarian / non_veg) produces
    # genuinely distinct, budget-respecting meals instead of always picking the cheapest vegan legume.
    def _food_tags(food: Food) -> set[str]:
        return {t.lower().strip() for t in json.loads(food.diet_tags_json or "[]") if isinstance(t, str) and t.strip()}

    anchor_tag: str | None = (
        "meat"
        if diet == "non_veg"
        else "egg"
        if diet == "eggetarian"
        else "dairy"
        if diet == "vegetarian"
        else None
    )
    if anchor_tag is not None:
        anchor_candidates = [
            f
            for f in ranked
            if anchor_tag in _food_tags(f)
            and _price(f) <= budget_inr
            and not (anchor_tag == "dairy" and f.id in {"tea_milk", "buttermilk"})
        ]
        if anchor_candidates:
            # Prefer highest nutrient density (especially protein/serving) within the user's budget
            anchor_candidates.sort(
                key=lambda f: (
                    -sum(
                        ((f.grams_per_unit / 100.0) * (nutrients.get(f.id, {}).get(c) or 0.0))
                        / max(PROTOTYPE_REFERENCE_VALUES.get(c, 1.0), 1e-6)
                        for c in priorities
                    ),
                    _price(f),
                    f.id,
                )
            )
            _add_food(anchor_candidates[0])

    # Pass 1: pick up to 2 solid main items (egg/legume/tiffin/hostel_meal/meat_fish) so dinner is a real meal
    for f in ranked:
        if solid_main_count >= 2 or len(chosen) >= 3:
            break
        if any(c["food_id"] == f.id for c in chosen):
            continue
        if f.category == "dairy":
            continue
        if total_cost + _price(f) > budget_inr:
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
        if total_cost + _price(f) > budget_inr:
            continue
        _add_food(f)

    shortfall = len(chosen) == 0 or total_cost > budget_inr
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
            "protein_g": round(total_protein, 1) if (protein_known and protein_all_known) else None,
            "carbs_g": round(total_carbs, 1) if (carbs_known and carbs_all_known) else None,
            "fat_g": round(total_fat, 1) if (fat_known and fat_all_known) else None,
        },
        "price_note": price_note,
        "prep_steps": build_hostel_prep_steps(chosen, km),
        "kitchen_mode": km,
        "no_fridge": nf,
        "kitchen_note": kitchen_note,
    }


def suggest_day_meals(
    db: Session,
    *,
    dinner_budget_inr: float,
    breakfast_budget_inr: float = DEFAULT_BREAKFAST_BUDGET_INR,
    lunch_budget_inr: float = DEFAULT_LUNCH_BUDGET_INR,
    diet_type: str = "eggetarian",
    allergens: list[str] | None = None,
    priority_nutrients: list[str] | None = None,
    dinner_plan: dict[str, Any] | None = None,
    user_id: str | None = None,
    kitchen_mode: str = "full",
    no_fridge: bool = False,
) -> dict[str, Any]:
    """Build a full-day (breakfast/lunch/dinner) meal plan with ₹180 default (45/65/70).

    Strictly avoids repeating foods across slots and preserves NULL != 0 on daily macros.
    """
    km = normalize_kitchen_mode(kitchen_mode)
    nf = bool(no_fridge)
    safe_breakfast = (
        breakfast_budget_inr if (math.isfinite(breakfast_budget_inr) and breakfast_budget_inr >= 0) else 0.0
    )
    safe_lunch = lunch_budget_inr if (math.isfinite(lunch_budget_inr) and lunch_budget_inr >= 0) else 0.0
    safe_dinner = dinner_budget_inr if (math.isfinite(dinner_budget_inr) and dinner_budget_inr >= 0) else 0.0

    dinner = dinner_plan or suggest_budget_meals(
        db,
        budget_inr=safe_dinner,
        diet_type=diet_type,
        allergens=allergens,
        priority_nutrients=priority_nutrients,
        meal_slot="dinner",
        user_id=user_id,
        kitchen_mode=km,
        no_fridge=nf,
    )
    used_ids = {i["food_id"] for i in (dinner.get("items") or []) if isinstance(i, dict) and i.get("food_id")}

    lunch = suggest_budget_meals(
        db,
        budget_inr=safe_lunch,
        diet_type=diet_type,
        allergens=allergens,
        priority_nutrients=priority_nutrients,
        meal_slot="lunch",
        exclude_ids=used_ids,
        user_id=user_id,
        kitchen_mode=km,
        no_fridge=nf,
    )
    if not lunch.get("items"):
        # Fallback without exclusion only if strict variety exhausted catalog
        lunch = suggest_budget_meals(
            db,
            budget_inr=safe_lunch,
            diet_type=diet_type,
            allergens=allergens,
            priority_nutrients=priority_nutrients,
            meal_slot="lunch",
            user_id=user_id,
            kitchen_mode=km,
            no_fridge=nf,
        )
    used_ids |= {i["food_id"] for i in (lunch.get("items") or []) if isinstance(i, dict) and i.get("food_id")}

    breakfast = suggest_budget_meals(
        db,
        budget_inr=safe_breakfast,
        diet_type=diet_type,
        allergens=allergens,
        priority_nutrients=priority_nutrients,
        meal_slot="breakfast",
        exclude_ids=used_ids,
        user_id=user_id,
        kitchen_mode=km,
        no_fridge=nf,
    )
    if not breakfast.get("items"):
        breakfast = suggest_budget_meals(
            db,
            budget_inr=safe_breakfast,
            diet_type=diet_type,
            allergens=allergens,
            priority_nutrients=priority_nutrients,
            meal_slot="breakfast",
            user_id=user_id,
            kitchen_mode=km,
            no_fridge=nf,
        )

    slots = {"breakfast": breakfast, "lunch": lunch, "dinner": dinner}
    for slot_name, slot_data in slots.items():
        slot_data.setdefault("slot", slot_name)
        slot_data.setdefault("status", "planned")

    daily_budget = round(safe_breakfast + safe_lunch + safe_dinner, 1)
    daily_cost = round(sum(float(s.get("approx_price_inr") or 0.0) for s in slots.values()), 1)

    incomplete = any(bool(s.get("incomplete_macros")) for s in slots.values())
    daily_shortfall = any(
        bool(s.get("budget_shortfall")) or not s.get("items") for s in slots.values()
    )
    macro_totals: dict[str, float] = {"protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0}
    macro_known = {"protein_g": False, "carbs_g": False, "fat_g": False}
    macro_all_known = {"protein_g": True, "carbs_g": True, "fat_g": True}
    kcal_total = 0.0
    slots_with_items = [s for s in slots.values() if s.get("items")]
    kcal_all_known = (
        not incomplete
        and not daily_shortfall
        and all((s.get("macros") or {}).get("kcal") is not None for s in slots_with_items)
    )

    for s in slots_with_items:
        m = s.get("macros") or {}
        for k in ("protein_g", "carbs_g", "fat_g"):
            val = m.get(k)
            if val is not None:
                macro_totals[k] += float(val)
                macro_known[k] = True
            else:
                macro_all_known[k] = False
        if m.get("kcal") is not None:
            kcal_total += float(m["kcal"])

    has_any_item = bool(slots_with_items)
    return {
        "breakfast": breakfast,
        "lunch": lunch,
        "dinner": dinner,
        "daily_budget_inr": daily_budget,
        "daily_approx_cost_inr": daily_cost,
        "daily_budget_shortfall": daily_shortfall,
        "daily_incomplete_macros": incomplete,
        "daily_macros": {
            "kcal": round(kcal_total) if (has_any_item and kcal_all_known and not daily_shortfall) else None,
            "protein_g": (
                round(macro_totals["protein_g"], 1)
                if (macro_known["protein_g"] and macro_all_known["protein_g"] and not daily_shortfall)
                else None
            ),
            "carbs_g": (
                round(macro_totals["carbs_g"], 1)
                if (macro_known["carbs_g"] and macro_all_known["carbs_g"] and not daily_shortfall)
                else None
            ),
            "fat_g": (
                round(macro_totals["fat_g"], 1)
                if (macro_known["fat_g"] and macro_all_known["fat_g"] and not daily_shortfall)
                else None
            ),
        },
        "default_split_note": (
            f"₹{daily_budget:.0f}/day split: ₹{safe_breakfast:.0f} breakfast · "
            f"₹{safe_lunch:.0f} lunch · ₹{safe_dinner:.0f} dinner (dinner adapts live)."
        ),
        "kitchen_mode": km,
        "no_fridge": nf,
        "kitchen_note": dinner.get("kitchen_note") or lunch.get("kitchen_note") or breakfast.get("kitchen_note"),
    }


def suggest_mess_addons(
    db: Session,
    user_id: str,
    existing_food_ids: set[str] | None = None,
    max_price_inr: float = 30.0,
    limit: int = 3,
    *,
    kitchen_mode: str = "full",
    no_fridge: bool = False,
) -> list[dict[str, Any]]:
    """Rank lowest-cost protein add-ons to complement a scanned hostel mess menu.

    Strictly honors diet_type (normalizing 'veg' -> 'vegetarian', fail-closed on unknown),
    allergens, UserFoodPriceOverride, hostel kitchen constraints, and NULL != 0 (never treats NULL protein_g as 0).
    """
    from app.db.models import Profile

    if limit <= 0:
        return []
    km = normalize_kitchen_mode(kitchen_mode)
    nf = bool(no_fridge)
    profile = db.get(Profile, user_id)
    diet = normalize_diet_type(profile.diet_type if profile else "eggetarian")
    if diet not in KNOWN_DIET_TYPES:
        return []
    allergen_set = {
        a.lower().strip()
        for a in json.loads((profile.allergens_json if profile else "[]") or "[]")
        if a
    }
    excluded = {fid for fid in (existing_food_ids or set()) if fid}
    price_overrides = user_price_map(db, user_id)

    protein_by_food: dict[str, float | None] = {
        row.food_id: row.per_100g
        for row in db.scalars(
            select(FoodNutrient).where(FoodNutrient.nutrient_code == "protein_g")
        ).all()
    }

    candidates: list[tuple[float, float, str, dict[str, Any]]] = []
    for f in db.scalars(select(Food)).all():
        if f.id in excluded:
            continue
        if not is_food_allowed_for_kitchen(f.id, km, nf):
            continue
        p_raw = price_overrides.get(f.id, f.approx_price_inr)
        if p_raw is None or not math.isfinite(float(p_raw)) or float(p_raw) <= 0:
            continue
        price = float(p_raw)

        # Strict NULL != 0: skip foods whose protein_g is NULL or non-positive
        per_100g = protein_by_food.get(f.id)
        if per_100g is None or not math.isfinite(float(per_100g)):
            continue
        protein_g = (float(per_100g) * float(f.grams_per_unit)) / 100.0
        if protein_g <= 0:
            continue

        tags = {t.lower().strip() for t in json.loads(f.diet_tags_json or "[]") if isinstance(t, str) and t.strip()}
        if diet == "vegan" and ({"egg", "meat", "dairy"} & tags):
            continue
        if diet == "vegetarian" and ({"egg", "meat"} & tags):
            continue
        if diet == "eggetarian" and "meat" in tags:
            continue
        if allergen_set & tags:
            continue

        ratio = protein_g / price
        candidates.append(
            (
                price,
                ratio,
                f.id,
                {
                    "food_id": f.id,
                    "name": f.name,
                    "approx_price_inr": round(price, 1),
                    "serving_unit": f.serving_unit,
                    "protein_g": round(protein_g, 1),
                    "protein_per_inr": round(ratio, 3),
                    "note": "Approximate price — user editable.",
                },
            )
        )

    if not candidates:
        return []

    budget_cap = float(max_price_inr) if math.isfinite(max_price_inr) and max_price_inr > 0 else 30.0
    affordable = [c for c in candidates if c[0] <= budget_cap]
    pool = affordable if affordable else candidates
    # If nothing fits max_price_inr, still surface the real lowest-cost options ranked by protein/rupee
    if affordable:
        pool.sort(key=lambda c: (-c[1], c[2]))
    else:
        pool.sort(key=lambda c: (c[0], -c[1], c[2]))
    return [c[3] for c in pool[:limit]]
