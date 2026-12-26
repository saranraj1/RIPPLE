from __future__ import annotations

import json
import math
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.context.events import to_local_date
from app.db.models import DayStatus, Event, Food, FoodNutrient, UserFoodPriceOverride


def user_price_map(db: Session, user_id: str) -> dict[str, float]:
    rows = db.scalars(
        select(UserFoodPriceOverride).where(UserFoodPriceOverride.user_id == user_id)
    ).all()
    return {r.food_id: float(r.approx_price_inr) for r in rows}

ASSESSABLE_NUTRIENTS: dict[str, tuple[str, str]] = {
    "protein_g": ("Protein", "g"),
    "carbs_g": ("Carbohydrates", "g"),
    "fat_g": ("Fat", "g"),
    "fibre_g": ("Fibre", "g"),
    "iron_mg": ("Iron", "mg"),
    "calcium_mg": ("Calcium", "mg"),
    "zinc_mg": ("Zinc", "mg"),
    "magnesium_mg": ("Magnesium", "mg"),
    "potassium_mg": ("Potassium", "mg"),
    "vit_c_mg": ("Vitamin C", "mg"),
    "vit_a_mcg": ("Vitamin A", "mcg"),
    "folate_mcg": ("Folate", "mcg"),
}

NON_ASSESSABLE_NUTRIENTS: tuple[dict[str, str], ...] = (
    {"code": "vit_b12_mcg", "label": "Vitamin B12", "reason": "Not assessable from food logs"},
    {"code": "vit_d_mcg", "label": "Vitamin D", "reason": "Not assessable from food logs"},
)


def calculate_day_nutrition(db: Session, user_id: str, date_str: str) -> dict[str, Any]:
    """NULL-safe nutrient aggregation with mass-based coverage percentages.

    Invariant: NULL nutrient values are NEVER treated as 0.
    Unresolved meal items (no food_id or missing qty) are excluded from totals and flagged.
    """
    events = db.scalars(
        select(Event)
        .where(Event.user_id == user_id, Event.event_type == "meal_logged")
        .order_by(Event.occurred_at.asc())
    ).all()

    day_items: list[dict[str, Any]] = []
    for ev in events:
        try:
            ev_date_str = to_local_date(ev.occurred_at).isoformat()
        except ValueError:
            ev_date_str = ev.occurred_at[:10]
        if ev_date_str != date_str:
            continue
        payload = json.loads(ev.payload_json)
        for item in payload.get("items", []):
            day_items.append(item)

    foods = {f.id: f for f in db.scalars(select(Food)).all()}
    price_overrides = user_price_map(db, user_id)
    nutrients_by_food: dict[str, dict[str, float | None]] = {}
    for row in db.scalars(select(FoodNutrient)).all():
        nutrients_by_food.setdefault(row.food_id, {})[row.nutrient_code] = row.per_100g

    resolved_grams: list[tuple[str, float]] = []
    unresolved_items: list[str] = []
    approx_cost_inr = 0.0
    total_mass_g = 0.0

    for item in day_items:
        fid = item.get("food_id")
        raw_qty = item.get("qty")
        food = foods.get(fid) if fid else None
        try:
            qty = float(raw_qty) if (raw_qty is not None and not isinstance(raw_qty, bool)) else 0.0
        except (TypeError, ValueError):
            qty = 0.0
        if food is None or not math.isfinite(qty) or qty <= 0:
            unresolved_items.append(str(item.get("name_as_said") or "unknown"))
            continue
        grams = qty * float(food.grams_per_unit)
        resolved_grams.append((food.id, grams))
        total_mass_g += grams
        unit_price = price_overrides.get(food.id, float(food.approx_price_inr))
        approx_cost_inr += qty * unit_price

    nutrients_out: dict[str, dict[str, Any]] = {}
    for code, (label, unit) in ASSESSABLE_NUTRIENTS.items():
        known_mass_g = 0.0
        lower_bound = 0.0
        for fid, grams in resolved_grams:
            val_per_100g = nutrients_by_food.get(fid, {}).get(code)
            if val_per_100g is not None and math.isfinite(float(val_per_100g)):
                known_mass_g += grams
                lower_bound += (grams / 100.0) * float(val_per_100g)
        coverage_pct = round((known_mass_g / total_mass_g) * 100.0, 1) if total_mass_g > 0 else 0.0
        has_data = known_mass_g > 0
        nutrients_out[code] = {
            "code": code,
            "label": label,
            "unit": unit,
            "lower_bound": round(lower_bound, 1) if has_data else None,
            "coverage_pct": coverage_pct,
            "known_mass_g": round(known_mass_g, 1),
        }

    ds = db.get(DayStatus, (user_id, date_str))
    is_complete = bool(ds.is_complete) if ds is not None else False

    return {
        "date": date_str,
        "is_complete": is_complete,
        "total_mass_g": round(total_mass_g, 1),
        "approx_cost_inr": round(approx_cost_inr, 1),
        "logged_item_count": len(resolved_grams),
        "unresolved_items": unresolved_items,
        "nutrients": nutrients_out,
        "non_assessable": list(NON_ASSESSABLE_NUTRIENTS),
    }
