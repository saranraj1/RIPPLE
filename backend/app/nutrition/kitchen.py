from __future__ import annotations

from typing import Literal

KitchenMode = Literal["full", "kettle", "none"]
PrepLevel = Literal["ready", "kettle", "kitchen"]

_VALID_KITCHEN_MODES: set[str] = {"full", "kettle", "none"}

# Maps food_id -> (prep_level, needs_fridge)
# Covers all 80 baseline foods in foods_seed.json + 3 shelf-stable hostel staples
# (sattu_drink, puffed_rice, milk_uht).
FOOD_KITCHEN_META: dict[str, tuple[PrepLevel, bool]] = {
    # Ready-to-eat, shelf-stable (no fridge needed)
    "roasted_chana": ("ready", False),
    "peanuts_roasted": ("ready", False),
    "groundnut_chikki": ("ready", False),
    "ellu_urundai": ("ready", False),
    "banana": ("ready", False),
    "apple": ("ready", False),
    "orange": ("ready", False),
    "guava": ("ready", False),
    "papaya": ("ready", False),
    "whey_protein": ("ready", False),
    "sprouts_moong": ("ready", False),
    "tea_milk": ("ready", False),
    "egg_boiled": ("ready", False),
    "sattu_drink": ("ready", False),
    "puffed_rice": ("ready", False),
    "milk_uht": ("ready", False),
    # Ready-to-eat, refrigerated
    "curd": ("ready", True),
    "buttermilk": ("ready", True),
    "milk": ("ready", True),
    "greek_yogurt": ("ready", True),
    # Electric kettle only, shelf-stable
    "masala_oats": ("kettle", False),
    # Electric kettle only, refrigerated (fresh milk)
    "oats_porridge": ("kettle", True),
    # Full kitchen, refrigerated (fresh dairy / meat / seafood curries)
    "chicken_curry": ("kitchen", True),
    "chicken_grilled": ("kitchen", True),
    "fish_curry": ("kitchen", True),
    "biryani": ("kitchen", True),
    "paneer_bhurji": ("kitchen", True),
    "paneer_butter_masala": ("kitchen", True),
    "paneer_roll": ("kitchen", True),
    "curd_rice": ("kitchen", True),
    # Full kitchen, ambient / freshly cooked tiffin, grains, legumes, veg
    "idli": ("kitchen", False),
    "dosa": ("kitchen", False),
    "egg_dosa": ("kitchen", False),
    "masala_dosa": ("kitchen", False),
    "rava_dosa": ("kitchen", False),
    "uthappam": ("kitchen", False),
    "pongal": ("kitchen", False),
    "upma": ("kitchen", False),
    "appam": ("kitchen", False),
    "idiappam": ("kitchen", False),
    "poori": ("kitchen", False),
    "vadai": ("kitchen", False),
    "sambar": ("kitchen", False),
    "chutney_coconut": ("kitchen", False),
    "chutney_tomato": ("kitchen", False),
    "cooked_rice": ("kitchen", False),
    "brown_rice": ("kitchen", False),
    "lemon_rice": ("kitchen", False),
    "tomato_rice": ("kitchen", False),
    "chapati": ("kitchen", False),
    "parotta": ("kitchen", False),
    "ragi_dosa": ("kitchen", False),
    "ragi_kali": ("kitchen", False),
    "poha": ("kitchen", False),
    "dal": ("kitchen", False),
    "moong_dal": ("kitchen", False),
    "chana_masala": ("kitchen", False),
    "rajma_chawal": ("kitchen", False),
    "black_chana": ("kitchen", False),
    "soya_chunks": ("kitchen", False),
    "keerai_kootu": ("kitchen", False),
    "poriyal_beans": ("kitchen", False),
    "cabbage_poriyal": ("kitchen", False),
    "mixed_veg_kurma": ("kitchen", False),
    "egg_podimas": ("kitchen", False),
    "egg_omelette": ("kitchen", False),
    "adai": ("kitchen", False),
    "pesarattu": ("kitchen", False),
    "sundal": ("kitchen", False),
    "kadala_curry": ("kitchen", False),
    "egg_curry": ("kitchen", False),
    "sambar_rice": ("kitchen", False),
    "rasam_rice": ("kitchen", False),
    "puttu": ("kitchen", False),
    "kuzhi_paniyaram": ("kitchen", False),
    "kothu_parotta": ("kitchen", False),
    "egg_fried_rice": ("kitchen", False),
    "chapati_egg_roll": ("kitchen", False),
    "murungai_keerai": ("kitchen", False),
    "carrot_poriyal": ("kitchen", False),
    "drumstick_sambar": ("kitchen", False),
    "sweet_potato": ("kitchen", False),
    "tomato_rasam": ("kitchen", False),
}


def normalize_kitchen_mode(val: str | None) -> KitchenMode:
    cleaned = (val or "").strip().lower()
    if cleaned in _VALID_KITCHEN_MODES:
        return cleaned  # type: ignore[return-value]
    return "full"


def is_food_allowed_for_kitchen(
    food_id: str,
    kitchen_mode: str = "full",
    no_fridge: bool = False,
) -> bool:
    """Return True if a food can be prepared/stored under the given hostel kitchen constraints.

    Unknown food IDs default conservatively to ("kitchen", False).
    """
    mode = normalize_kitchen_mode(kitchen_mode)
    prep_level, needs_fridge = FOOD_KITCHEN_META.get(food_id, ("kitchen", False))
    if no_fridge and needs_fridge:
        return False
    if mode == "none":
        return prep_level == "ready"
    if mode == "kettle":
        return prep_level in {"ready", "kettle"}
    return True


def build_hostel_prep_steps(items: list[dict], kitchen_mode: str) -> list[dict]:
    """Return 2-3 concise, zero-stove hostel prep steps tailored to 'none' or 'kettle'.

    Returns [] for 'full' kitchen mode or when no items are provided.
    """
    mode = normalize_kitchen_mode(kitchen_mode)
    if mode == "full" or not items:
        return []

    food_ids = [str(it.get("food_id") or "") for it in items if isinstance(it, dict)]
    names = [str(it.get("name") or it.get("food_id") or "").strip() for it in items if isinstance(it, dict)]
    names_str = ", ".join(n for n in names if n) or "your selected items"

    has_kettle_item = any(FOOD_KITCHEN_META.get(fid, ("kitchen", False))[0] == "kettle" for fid in food_ids)
    has_drink_mix = any(fid in {"sattu_drink", "whey_protein"} for fid in food_ids)
    has_egg = "egg_boiled" in food_ids
    has_dry_snack = any(
        fid in {"roasted_chana", "peanuts_roasted", "puffed_rice", "groundnut_chikki", "ellu_urundai"}
        for fid in food_ids
    )

    if mode == "kettle":
        steps: list[dict] = []
        if has_kettle_item:
            kettle_names = ", ".join(
                str(it.get("name") or it.get("food_id"))
                for it in items
                if isinstance(it, dict)
                and FOOD_KITCHEN_META.get(str(it.get("food_id") or ""), ("kitchen", False))[0] == "kettle"
            )
            steps.append(
                {
                    "step": 1,
                    "title": "Boil water in kettle",
                    "detail": f"Heat ~250 ml drinking water in your electric kettle and pour over {kettle_names}. Cover with a plate for 3 minutes.",
                    "minutes": 4,
                }
            )
        else:
            steps.append(
                {
                    "step": 1,
                    "title": "Gather ready items",
                    "detail": f"Lay out {names_str} with clean drinking water and a bowl/mug.",
                    "minutes": 1,
                }
            )

        if has_drink_mix:
            steps.append(
                {
                    "step": 2,
                    "title": "Mix drink smoothly",
                    "detail": "Stir sattu or whey into room-temperature water (or milk) in a shaker/bottle with zero lumps.",
                    "minutes": 1,
                }
            )
        elif has_egg:
            steps.append(
                {
                    "step": 2,
                    "title": "Prep eggs & sides",
                    "detail": "Peel boiled eggs and sprinkle a pinch of salt and pepper; pair with the rest of your meal.",
                    "minutes": 2,
                }
            )
        else:
            steps.append(
                {
                    "step": 2,
                    "title": "Combine & season",
                    "detail": f"Plate {names_str} together; add a pinch of salt, chilli flakes, or lemon if handy.",
                    "minutes": 1,
                }
            )

        steps.append(
            {
                "step": 3,
                "title": "Rinse & eat warm",
                "detail": "Unplug the kettle, rinse it right after pouring while still loose, and eat your meal immediately.",
                "minutes": 1,
            }
        )
        return steps

    # mode == "none" (no stove, no kettle)
    steps = [
        {
            "step": 1,
            "title": "Open & portion ready items",
            "detail": f"Set out {names_str} on a clean plate or bowl — no heating needed.",
            "minutes": 1,
        }
    ]
    if has_drink_mix:
        steps.append(
            {
                "step": 2,
                "title": "Shake your drink",
                "detail": "Add sattu or whey powder to ~250 ml drinking water (or UHT milk), shake well for 20 seconds, and drink fresh.",
                "minutes": 1,
            }
        )
    elif has_dry_snack:
        steps.append(
            {
                "step": 2,
                "title": "Toss & eat with water",
                "detail": "Mix dry staples like roasted chana or murmura together with a pinch of salt or lemon if available.",
                "minutes": 1,
            }
        )
    else:
        steps.append(
            {
                "step": 2,
                "title": "Eat straight away",
                "detail": "Peel/open chilled or shelf-stable packs and consume right away to keep food fresh.",
                "minutes": 1,
            }
        )
    return steps
