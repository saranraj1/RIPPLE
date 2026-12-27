from __future__ import annotations

import json
import math
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.db.models import Food, FoodNutrient, Profile, User
from app.interpret.food_resolver import resolve_meal_items
from app.nutrition.calculator import user_price_map
from app.nutrition.kitchen import (
    KitchenMode,
    normalize_kitchen_mode,
)
from app.nutrition.recommendations import normalize_diet_type
from app.sarvam.client import SarvamError
from app.sarvam.llm import chat_json

Occasion = Literal["post_workout", "breakfast", "dinner", "snack"]

_OCCASION_LABELS: dict[str, str] = {
    "post_workout": "Post-Workout",
    "breakfast": "Hostel Breakfast",
    "dinner": "Quick Dinner",
    "snack": "Shelf Snack",
}

_FORBIDDEN_NON_FULL_WORDS_RE = re.compile(
    r"\b(stove|gas|burner|fry|fried|frying|pan|tawa|kadai|skillet|saute|sauté|boil\s+on|pressure\s+cooker|cooker|oven|bake|roast|roasting|simmer|flame)\b",
    re.IGNORECASE,
)

_PANTRY_NUTRIENTS = ("protein_g", "carbs_g", "fat_g", "fibre_g")


class PantryRecipeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    items: list[str] = Field(min_length=1, max_length=6)
    kitchen_mode: Literal["none", "kettle", "full"] | None = None
    occasion: Occasion = "post_workout"

    @field_validator("items")
    @classmethod
    def _clean_items(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for raw in value:
            s = raw.strip()
            if not s:
                raise ValueError("Ingredient items must not be blank.")
            if len(s) > 60:
                raise ValueError("Each ingredient must be 60 characters or fewer.")
            cleaned.append(s)
        if not cleaned:
            raise ValueError("Provide at least 1 ingredient.")
        if len(cleaned) > 6:
            raise ValueError("Provide at most 6 ingredients.")
        return cleaned


class PantryStepLLM(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step: int = Field(ge=1, le=4)
    title: str = Field(min_length=2, max_length=60)
    detail: str = Field(min_length=4, max_length=260)
    minutes: int = Field(ge=1, le=45)


class PantryRecipeLLMOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=80)
    prep_steps: list[PantryStepLLM] = Field(min_length=2, max_length=4)


def _has_forbidden_stove_language(title: str, steps: list[PantryStepLLM]) -> bool:
    if _FORBIDDEN_NON_FULL_WORDS_RE.search(title):
        return True
    for st in steps:
        if _FORBIDDEN_NON_FULL_WORDS_RE.search(st.title) or _FORBIDDEN_NON_FULL_WORDS_RE.search(st.detail):
            return True
    return False


def _load_profile_kitchen_mode(profile: Profile) -> KitchenMode:
    try:
        standing = json.loads(profile.standing_constraints_json or "{}")
    except (TypeError, ValueError):
        standing = {}
    if not isinstance(standing, dict):
        standing = {}
    return normalize_kitchen_mode(standing.get("kitchen_mode"))


def _compute_pantry_totals(
    db: Session,
    user_id: str,
    profile: Profile,
    resolved_rows: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    """Deterministically sum lower-bound macros, cost, coverage & allergen flags (NULL != 0)."""
    foods_by_id = {f.id: f for f in db.scalars(select(Food)).all()}
    overrides = user_price_map(db, user_id)

    nutrients_by_food: dict[str, dict[str, float | None]] = {}
    for row in db.scalars(select(FoodNutrient)).all():
        nutrients_by_food.setdefault(row.food_id, {})[row.nutrient_code] = row.per_100g

    try:
        raw_allergens = json.loads(profile.allergens_json or "[]")
        allergen_set = {
            str(a).strip().lower()
            for a in (raw_allergens if isinstance(raw_allergens, list) else [])
            if str(a).strip()
        }
    except (TypeError, ValueError):
        allergen_set = set()

    diet = normalize_diet_type(profile.diet_type)
    enriched_items: list[dict[str, Any]] = []
    allergen_warnings: list[str] = []
    seen_warnings: set[str] = set()

    total_mass_g = 0.0
    total_cost_inr = 0.0
    any_price_known = False

    sums: dict[str, float] = {k: 0.0 for k in _PANTRY_NUTRIENTS}
    known_any: dict[str, bool] = {k: False for k in _PANTRY_NUTRIENTS}
    known_mass: dict[str, float] = {k: 0.0 for k in _PANTRY_NUTRIENTS}

    for row in resolved_rows:
        fid = str(row.get("food_id") or "")
        food = foods_by_id.get(fid)
        if food is None:
            continue

        grams = float(food.grams_per_unit) if food.grams_per_unit and food.grams_per_unit > 0 else 0.0
        total_mass_g += grams

        price_val = overrides.get(food.id)
        price_source = "user_override" if price_val is not None else "catalog"
        if price_val is None and food.approx_price_inr is not None:
            price_val = float(food.approx_price_inr)
        if price_val is not None and math.isfinite(price_val) and price_val >= 0:
            total_cost_inr += price_val
            any_price_known = True
        else:
            price_val = None

        nmap = nutrients_by_food.get(food.id, {})
        item_macros: dict[str, float | None] = {}
        for code in _PANTRY_NUTRIENTS:
            per_100 = nmap.get(code)
            if per_100 is not None and math.isfinite(per_100) and grams > 0:
                val = round((grams / 100.0) * float(per_100), 1)
                item_macros[code] = val
                sums[code] += (grams / 100.0) * float(per_100)
                known_any[code] = True
                known_mass[code] += grams
            else:
                item_macros[code] = None

        try:
            tags_raw = json.loads(food.diet_tags_json or "[]")
            tags = {str(t).strip().lower() for t in (tags_raw if isinstance(tags_raw, list) else []) if str(t).strip()}
        except (TypeError, ValueError):
            tags = set()

        matched_allergens = sorted(allergen_set & tags)
        if matched_allergens:
            warn_msg = f"{food.name} contains your flagged allergen: {', '.join(matched_allergens)}."
            if warn_msg not in seen_warnings:
                seen_warnings.add(warn_msg)
                allergen_warnings.append(warn_msg)

        diet_conflict: str | None = None
        if diet == "vegan" and ({"egg", "meat", "dairy"} & tags):
            diet_conflict = "Contains animal product (profile is vegan)."
        elif diet == "vegetarian" and ({"egg", "meat"} & tags):
            diet_conflict = "Contains egg/meat (profile is vegetarian)."
        elif diet == "eggetarian" and "meat" in tags:
            diet_conflict = "Contains meat (profile is eggetarian)."

        enriched_items.append(
            {
                "name_as_said": str(row.get("name_as_said") or food.name),
                "food_id": food.id,
                "name": food.name,
                "qty": 1.0,
                "unit": food.serving_unit,
                "grams": round(grams, 1),
                "approx_price_inr": round(price_val, 1) if price_val is not None else None,
                "price_source": price_source,
                "protein_g": item_macros["protein_g"],
                "carbs_g": item_macros["carbs_g"],
                "fat_g": item_macros["fat_g"],
                "fibre_g": item_macros["fibre_g"],
                "allergens": matched_allergens,
                "diet_conflict": diet_conflict,
            }
        )

    coverage_pct: dict[str, int] = {}
    for code in _PANTRY_NUTRIENTS:
        coverage_pct[code] = int(round((known_mass[code] / total_mass_g) * 100)) if total_mass_g > 0 else 0

    totals = {
        "protein_g": round(sums["protein_g"], 1) if known_any["protein_g"] else None,
        "carbs_g": round(sums["carbs_g"], 1) if known_any["carbs_g"] else None,
        "fat_g": round(sums["fat_g"], 1) if known_any["fat_g"] else None,
        "fibre_g": round(sums["fibre_g"], 1) if known_any["fibre_g"] else None,
        "approx_price_inr": round(total_cost_inr, 1) if any_price_known else None,
        "total_mass_g": round(total_mass_g, 1),
        "coverage_pct": coverage_pct,
        "price_note": "Approximate price — user editable.",
    }
    return totals, enriched_items, allergen_warnings


def build_deterministic_pantry_recipe(
    enriched_items: list[dict[str, Any]],
    kitchen_mode: KitchenMode,
    occasion: Occasion,
) -> tuple[str, list[dict[str, Any]]]:
    """Build a realistic, safe hostel title + 2-4 prep steps with zero LLM dependency.

    Strictly forbids stove/fry/roast words when kitchen_mode is 'none' or 'kettle'.
    """
    occ_label = _OCCASION_LABELS.get(occasion, "Quick Hostel Plate")
    if not enriched_items:
        return (
            f"No matched ingredients for {occ_label}",
            [
                {
                    "step": 1,
                    "title": "Pick catalog items",
                    "detail": "Try common hostel staples like milk, banana, oats, boiled egg, or sprouts.",
                    "minutes": 1,
                },
                {
                    "step": 2,
                    "title": "Keep totals honest",
                    "detail": "Unknown items stay excluded so macros are never guessed.",
                    "minutes": 1,
                },
            ],
        )

    names = [str(it["name"]) for it in enriched_items]
    head = " & ".join(names[:2]) if len(names) >= 2 else names[0]
    if len(names) > 2:
        title = f"{occ_label}: {head} Bowl"
    else:
        title = f"{occ_label}: {head}"
    names_str = ", ".join(names)

    fids = {str(it["food_id"]) for it in enriched_items}
    has_oats = bool({"masala_oats", "oats_porridge"} & fids)
    has_liquid = bool({"milk", "milk_uht", "buttermilk", "sattu_drink", "whey_protein", "curd"} & fids)

    if kitchen_mode == "none":
        steps: list[dict[str, Any]] = [
            {
                "step": 1,
                "title": "Rinse & portion",
                "detail": f"Set out {names_str} in a clean bowl or mug. Peel fruits or crack shells cleanly.",
                "minutes": 2,
            }
        ]
        if has_liquid:
            steps.append(
                {
                    "step": 2,
                    "title": "Mix chilled or room-temp",
                    "detail": "Combine liquid staples with soft or crushed dry items and stir well for 30 seconds.",
                    "minutes": 1,
                }
            )
        else:
            steps.append(
                {
                    "step": 2,
                    "title": "Toss together",
                    "detail": "Plate everything side by side or toss dry items together with salt, pepper, or lemon.",
                    "minutes": 1,
                }
            )
        steps.append(
            {
                "step": 3,
                "title": "Eat fresh right away",
                "detail": "No heating needed. Drink a glass of clean water alongside and finish promptly.",
                "minutes": 1,
            }
        )
        return title[:80], steps

    if kitchen_mode == "kettle":
        steps = []
        if has_oats:
            steps.append(
                {
                    "step": 1,
                    "title": "Pour hot kettle water",
                    "detail": "Heat ~250 ml water in your electric kettle, pour over oats, and cover with a plate for 3 minutes.",
                    "minutes": 4,
                }
            )
        else:
            steps.append(
                {
                    "step": 1,
                    "title": "Warm drinking water",
                    "detail": f"Set out {names_str}. Use your electric kettle only to warm water for mixing or rinsing.",
                    "minutes": 2,
                }
            )
        steps.append(
            {
                "step": 2,
                "title": "Assemble the bowl",
                "detail": f"Layer {names_str} in a clean bowl or mug. Mash soft fruit or mix powder drinks until smooth.",
                "minutes": 2,
            }
        )
        steps.append(
            {
                "step": 3,
                "title": "Unplug, rinse & eat",
                "detail": "Unplug the kettle immediately, rinse while still loose, season lightly, and eat warm.",
                "minutes": 1,
            }
        )
        return title[:80], steps

    # kitchen_mode == "full"
    return (
        title[:80],
        [
            {
                "step": 1,
                "title": "Prep ingredients",
                "detail": f"Gather and portion {names_str}; wash produce and keep bowls ready.",
                "minutes": 3,
            },
            {
                "step": 2,
                "title": "Cook or warm lightly",
                "detail": "Cook any raw items thoroughly on medium heat until done, keeping oil minimal.",
                "minutes": 7,
            },
            {
                "step": 3,
                "title": "Combine, season & serve",
                "detail": "Bring everything together with a pinch of salt, pepper, or lemon and serve warm.",
                "minutes": 2,
            },
        ],
    )


async def build_pantry_recipe(
    db: Session,
    user: User,
    profile: Profile,
    body: PantryRecipeRequest,
) -> dict[str, Any]:
    km: KitchenMode = normalize_kitchen_mode(body.kitchen_mode) if body.kitchen_mode else _load_profile_kitchen_mode(profile)
    allow_ai = settings.sarvam_mode() == "live" and profile.consent_sarvam_at is not None

    meal_inputs = [{"name_as_said": item, "qty": 1.0, "unit": None, "slot": None} for item in body.items]
    resolved_all = await resolve_meal_items(
        db,
        meal_inputs,
        allow_transliterate=allow_ai,
    )

    resolved_rows: list[dict[str, Any]] = []
    unresolved_items: list[dict[str, str]] = []
    for r in resolved_all:
        status = str(r.get("status") or "unresolved")
        fid = r.get("food_id")
        if status == "resolved" and fid:
            resolved_rows.append(r)
        elif status == "ambiguous" and r.get("candidates"):
            unresolved_items.append(
                {
                    "name": str(r.get("name_as_said") or ""),
                    "status": "Unknown (excluded from totals)",
                    "reason": "Ambiguous match — try a more specific name.",
                }
            )
        else:
            unresolved_items.append(
                {
                    "name": str(r.get("name_as_said") or ""),
                    "status": "Unknown (excluded from totals)",
                    "reason": "Not found in the 83-food catalog.",
                }
            )

    totals, enriched_items, allergen_warnings = await run_in_threadpool(
        _compute_pantry_totals,
        db,
        user.id,
        profile,
        resolved_rows,
    )

    from sqlalchemy import func
    catalog_count = int(await run_in_threadpool(lambda: db.scalar(select(func.count(Food.id))) or 0))
    for u in unresolved_items:
        if u.get("reason") == "Not found in the 83-food catalog.":
            u["reason"] = f"Not found in the {catalog_count}-food catalog."

    det_title, det_steps = build_deterministic_pantry_recipe(enriched_items, km, body.occasion)
    title = det_title
    prep_steps = det_steps
    recipe_source: Literal["sarvam_105b", "deterministic"] = "deterministic"
    latency_ms = 0

    if allow_ai and enriched_items:
        mode_rule = {
            "none": (
                "NO COOKING ALLOWED (no stove, no kettle, no microwave, no gas, no oven). "
                "Do NOT use words like stove, gas, fry, roast, pan, tawa, saute, simmer, or cooker."
            ),
            "kettle": (
                "ELECTRIC KETTLE ONLY (no stove, no gas, no frying pan). "
                "You may only boil/warm water in a kettle and soak/mix. "
                "Do NOT use words like stove, gas, fry, roast, pan, tawa, saute, simmer, or cooker."
            ),
            "full": "Regular hostel stove/kitchen available. Keep steps fast and realistic (under 15 min).",
        }[km]

        item_list = ", ".join(it["name"] for it in enriched_items)
        system_prompt = (
            "You are a practical Indian hostel food helper. "
            "Return ONLY a valid JSON object matching this exact schema: "
            '{"title": string, "prep_steps": [{"step": 1, "title": string, "detail": string, "minutes": int}]}. '
            "Rules:\n"
            "- Output 2 to 4 concise prep steps total.\n"
            "- NEVER mention calories, protein grams, carbs, fat, or rupee prices (totals are computed separately in Python).\n"
            "- Use ONLY the provided ingredients plus water, salt, pepper, or lemon.\n"
            f"- Kitchen constraint: {mode_rule}\n"
            "- No markdown fences, no extra keys."
        )
        user_prompt = (
            f"Occasion: {_OCCASION_LABELS.get(body.occasion, body.occasion)}\n"
            f"Kitchen mode: {km}\n"
            f"Ingredients: {item_list}"
        )
        try:
            llm_res = await chat_json(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
                max_tokens=420,
            )
            parsed = json.loads(llm_res["content"])
            validated = PantryRecipeLLMOutput.model_validate(parsed)
            if km != "full" and _has_forbidden_stove_language(validated.title, validated.prep_steps):
                # Enforce hard kitchen-mode safety invariant: never leak stove steps.
                recipe_source = "deterministic"
            else:
                title = validated.title.strip()
                prep_steps = [
                    {
                        "step": idx + 1,
                        "title": st.title.strip(),
                        "detail": st.detail.strip(),
                        "minutes": st.minutes,
                    }
                    for idx, st in enumerate(validated.prep_steps)
                ]
                recipe_source = "sarvam_105b"
                latency_ms = int(round(float(llm_res.get("latency_ms") or 0)))
        except (SarvamError, ValidationError, ValueError, TypeError):
            recipe_source = "deterministic"
            latency_ms = 0

    return {
        "title": title,
        "occasion": body.occasion,
        "kitchen_mode": km,
        "resolved_items": enriched_items,
        "unresolved_items": unresolved_items,
        "totals": totals,
        "prep_steps": prep_steps,
        "allergen_warnings": allergen_warnings,
        "recipe_source": recipe_source,
        "latency_ms": latency_ms,
    }
