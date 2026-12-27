from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.db.models import FoodNutrient, Profile, UserFoodPriceOverride
from app.db.seed import seed_exercises, seed_foods
from app.db.session import SessionLocal, init_db
from app.main import app
from app.nutrition.gap_rescue import build_gap_rescue
from app.nutrition.kitchen import (
    FOOD_KITCHEN_META,
    build_hostel_prep_steps,
    is_food_allowed_for_kitchen,
    normalize_kitchen_mode,
)
from app.nutrition.recommendations import (
    suggest_budget_meals,
    suggest_day_meals,
    suggest_mess_addons,
)

SEED_PATH = Path(__file__).resolve().parents[1] / "app" / "data" / "foods_seed.json"


def _register_user(client: TestClient, **overrides) -> dict[str, str]:
    uname = f"hostel_{uuid.uuid4().hex[:8]}"
    payload = {
        "username": uname,
        "password": "TestPassword!123",
        "label": "Hostel Student",
        "goal": "muscle_gain",
        "diet_type": "eggetarian",
        "allergens": [],
        "experience_level": "beginner",
        "preferred_language": "en-IN",
        "consent_sarvam": False,
    }
    payload.update(overrides)
    r = client.post("/api/auth/register", json=payload)
    assert r.status_code == 200, r.text
    d = r.json()
    return {
        "user_id": d["user_id"],
        "X-User-Id": d["user_id"],
        "Authorization": f"Bearer {d['session_token']}",
    }


def _auth_headers(u: dict[str, str]) -> dict[str, str]:
    return {"X-User-Id": u["X-User-Id"], "Authorization": u["Authorization"]}


def test_food_kitchen_meta_covers_all_83_seed_foods_and_unknown_defaults_kitchen():
    seed_foods_list = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    seed_ids = {item["id"] for item in seed_foods_list}
    assert len(seed_ids) == 83
    assert {"sattu_drink", "puffed_rice", "milk_uht"}.issubset(seed_ids)
    assert seed_ids.issubset(set(FOOD_KITCHEN_META.keys()))

    # Unknown food IDs default conservatively to ("kitchen", False)
    assert is_food_allowed_for_kitchen("mystery_curry_xyz", "none", False) is False
    assert is_food_allowed_for_kitchen("mystery_curry_xyz", "kettle", False) is False
    assert is_food_allowed_for_kitchen("mystery_curry_xyz", "full", True) is True

    # Mode normalization defaults to "full"
    assert normalize_kitchen_mode(None) == "full"
    assert normalize_kitchen_mode("invalid") == "full"
    assert normalize_kitchen_mode("KETTLE") == "kettle"
    assert normalize_kitchen_mode("none") == "none"

    # Explicit shelf-stable & fridge checks
    assert is_food_allowed_for_kitchen("sattu_drink", "none", True) is True
    assert is_food_allowed_for_kitchen("puffed_rice", "none", True) is True
    assert is_food_allowed_for_kitchen("milk_uht", "none", True) is True
    assert is_food_allowed_for_kitchen("milk", "none", True) is False
    assert is_food_allowed_for_kitchen("curd", "none", True) is False
    assert is_food_allowed_for_kitchen("greek_yogurt", "kettle", True) is False
    assert is_food_allowed_for_kitchen("masala_oats", "none", False) is False
    assert is_food_allowed_for_kitchen("masala_oats", "kettle", True) is True
    assert is_food_allowed_for_kitchen("oats_porridge", "kettle", True) is False
    assert is_food_allowed_for_kitchen("oats_porridge", "kettle", False) is True
    assert is_food_allowed_for_kitchen("chapati", "kettle", False) is False
    assert is_food_allowed_for_kitchen("chicken_curry", "full", True) is False


def test_new_staples_preserve_null_not_zero_in_db():
    init_db()
    with SessionLocal() as db:
        seed_foods(db)
        rows = (
            db.query(FoodNutrient)
            .filter(FoodNutrient.food_id.in_(["sattu_drink", "puffed_rice", "milk_uht"]))
            .all()
        )
        by_food: dict[str, dict[str, float | None]] = {}
        for row in rows:
            by_food.setdefault(row.food_id, {})[row.nutrient_code] = row.per_100g

        # Verify macros exist and unverified micros remain strictly None (never 0)
        assert by_food["sattu_drink"]["protein_g"] == 20.6
        assert by_food["sattu_drink"]["iron_mg"] is None
        assert by_food["sattu_drink"]["calcium_mg"] is None
        assert by_food["sattu_drink"]["vit_c_mg"] is None

        assert by_food["puffed_rice"]["carbs_g"] == 79.0
        assert by_food["puffed_rice"]["iron_mg"] is None
        assert by_food["puffed_rice"]["folate_mcg"] is None

        assert by_food["milk_uht"]["protein_g"] == 3.1
        assert by_food["milk_uht"]["calcium_mg"] == 120.0
        assert by_food["milk_uht"]["iron_mg"] is None
        assert by_food["milk_uht"]["vit_a_mcg"] is None


def test_none_and_no_fridge_filters_across_recommendations_addons_and_gap_rescue():
    init_db()
    with TestClient(app) as client:
        u = _register_user(client, diet_type="eggetarian")
        headers = _auth_headers(u)
        uid = u["user_id"]
        try:
            with SessionLocal() as db:
                seed_foods(db)
                seed_exercises(db)

                # 1. suggest_budget_meals
                dinner = suggest_budget_meals(
                    db,
                    budget_inr=100,
                    diet_type="eggetarian",
                    kitchen_mode="none",
                    no_fridge=True,
                    user_id=uid,
                )
                assert dinner["items"], "Expected ready shelf-stable dinner items"
                assert dinner["kitchen_mode"] == "none"
                assert dinner["no_fridge"] is True
                assert len(dinner["prep_steps"]) >= 2
                for it in dinner["items"]:
                    assert is_food_allowed_for_kitchen(it["food_id"], "none", True), f"Disallowed: {it['food_id']}"

                # 2. suggest_day_meals
                day = suggest_day_meals(
                    db,
                    dinner_budget_inr=80,
                    breakfast_budget_inr=50,
                    lunch_budget_inr=70,
                    diet_type="eggetarian",
                    kitchen_mode="none",
                    no_fridge=True,
                    user_id=uid,
                )
                assert day["kitchen_mode"] == "none"
                assert day["no_fridge"] is True
                for slot in ("breakfast", "lunch", "dinner"):
                    for it in day[slot]["items"]:
                        assert is_food_allowed_for_kitchen(it["food_id"], "none", True), (
                            f"{slot} had disallowed item: {it['food_id']}"
                        )

                # 3. suggest_mess_addons
                addons = suggest_mess_addons(
                    db,
                    uid,
                    max_price_inr=50,
                    limit=5,
                    kitchen_mode="none",
                    no_fridge=True,
                )
                assert addons
                for it in addons:
                    assert is_food_allowed_for_kitchen(it["food_id"], "none", True), (
                        f"Addon disallowed: {it['food_id']}"
                    )

                # 4. build_gap_rescue reads kitchen_mode / no_fridge from standing_constraints_json
                prof = db.get(Profile, uid)
                assert prof is not None
                standing = json.loads(prof.standing_constraints_json or "{}")
                standing["kitchen_mode"] = "none"
                standing["no_fridge"] = True
                prof.standing_constraints_json = json.dumps(standing)
                db.commit()

                rescue = build_gap_rescue(db, uid)
                assert rescue["kitchen_mode"] == "none"
                assert rescue["no_fridge"] is True
                for pick in rescue["sample_picks"]:
                    for s in pick["suggestions"]:
                        assert is_food_allowed_for_kitchen(s["food_id"], "none", True), (
                            f"Gap rescue sample pick disallowed: {s['food_id']}"
                        )
        finally:
            client.delete("/api/me", headers=headers)


def test_kettle_mode_allows_ready_and_masala_oats_and_excludes_kitchen():
    init_db()
    with SessionLocal() as db:
        seed_foods(db)
        meal = suggest_budget_meals(
            db,
            budget_inr=120,
            diet_type="veg",
            meal_slot="dinner",
            kitchen_mode="kettle",
            no_fridge=True,
        )
        assert meal["kitchen_mode"] == "kettle"
        assert meal["no_fridge"] is True
        assert meal["items"]
        assert len(meal["prep_steps"]) >= 2
        for it in meal["items"]:
            prep_level, needs_fridge = FOOD_KITCHEN_META[it["food_id"]]
            assert prep_level in {"ready", "kettle"}, f"Kitchen item leaked: {it['food_id']}"
            assert not needs_fridge, f"Fridge item leaked: {it['food_id']}"

        # Explicit check that masala_oats is allowed in kettle+no_fridge and can appear in steps
        steps = build_hostel_prep_steps(
            [{"food_id": "masala_oats", "name": "Masala Oats"}], "kettle"
        )
        assert len(steps) == 3
        assert "kettle" in steps[0]["title"].lower()
        assert "stove" not in json.dumps(steps).lower()
        assert build_hostel_prep_steps([{"food_id": "masala_oats", "name": "Masala Oats"}], "full") == []


def test_veg_normalization_allergens_price_override_and_non_veg_honest_note():
    init_db()
    with TestClient(app) as client:
        u = _register_user(client, diet_type="veg", allergens=["dairy", "nuts"])
        headers = _auth_headers(u)
        uid = u["user_id"]
        try:
            with SessionLocal() as db:
                seed_foods(db)

                # Set custom price override making sattu_drink super cheap (₹5)
                db.add(
                    UserFoodPriceOverride(
                        user_id=uid,
                        food_id="sattu_drink",
                        approx_price_inr=5.0,
                        updated_at=datetime.now(timezone.utc),
                    )
                )
                db.commit()

                veg_meal = suggest_budget_meals(
                    db,
                    budget_inr=60,
                    diet_type="veg",
                    allergens=["dairy", "nuts"],
                    kitchen_mode="none",
                    no_fridge=True,
                    user_id=uid,
                )
                veg_ids = {it["food_id"] for it in veg_meal["items"]}
                # Dairy & nuts excluded
                assert "milk_uht" not in veg_ids
                assert "peanuts_roasted" not in veg_ids
                assert "groundnut_chikki" not in veg_ids
                assert "ellu_urundai" not in veg_ids
                assert "whey_protein" not in veg_ids
                assert "egg_boiled" not in veg_ids
                # Price override applied when sattu_drink is selected
                for it in veg_meal["items"]:
                    if it["food_id"] == "sattu_drink":
                        assert it["approx_price_inr"] == 5.0

                # Non-veg honest fallback note when no stove/fridge
                nv_meal = suggest_budget_meals(
                    db,
                    budget_inr=100,
                    diet_type="non_veg",
                    kitchen_mode="none",
                    no_fridge=True,
                )
                assert nv_meal["kitchen_note"] is not None
                assert "stove" in nv_meal["kitchen_note"].lower()
                assert "fridge" in nv_meal["kitchen_note"].lower()
                for it in nv_meal["items"]:
                    assert it["food_id"] not in {"chicken_curry", "chicken_grilled", "fish_curry", "biryani"}

                # Full kitchen non-veg has no fallback warning note
                nv_full = suggest_budget_meals(
                    db,
                    budget_inr=150,
                    diet_type="non_veg",
                    kitchen_mode="full",
                    no_fridge=False,
                )
                assert nv_full["kitchen_note"] is None
        finally:
            client.delete("/api/me", headers=headers)


def test_patch_profile_persists_kitchen_mode_no_fridge_and_updates_plan():
    with TestClient(app) as client:
        u = _register_user(client, diet_type="eggetarian")
        headers = _auth_headers(u)
        try:
            r = client.patch(
                "/api/me/profile",
                headers=headers,
                json={"kitchen_mode": "none", "no_fridge": True},
            )
            assert r.status_code == 200, r.text
            data = r.json()
            sc = data["profile"]["standing_constraints"]
            assert sc["kitchen_mode"] == "none"
            assert sc["no_fridge"] is True

            plan = data["plan_bundle"]["plan"]
            trace = data["plan_bundle"]["trace"]
            assert plan["dinner"]["kitchen_mode"] == "none"
            assert plan["dinner"]["no_fridge"] is True
            assert plan["meals"]["kitchen_mode"] == "none"
            assert plan["meals"]["no_fridge"] is True
            for it in plan["dinner"]["items"]:
                assert is_food_allowed_for_kitchen(it["food_id"], "none", True)
            assert any("kitchen_mode=none" in t["trigger"] for t in trace)
            assert any("no_fridge=true" in t["trigger"] for t in trace)

            # Simulate override (read-only) to kettle mode
            sim = client.post(
                "/api/plan/simulate",
                headers=headers,
                json={"kitchen_mode": "kettle", "no_fridge": False},
            )
            assert sim.status_code == 200, sim.text
            sim_data = sim.json()
            assert sim_data["persisted"] is False
            assert sim_data["overrides"]["kitchen_mode"] == "kettle"
            assert sim_data["overrides"]["no_fridge"] is False
            assert sim_data["plan"]["dinner"]["kitchen_mode"] == "kettle"

            # Profile remains untouched after simulate
            g = client.get("/api/me/profile", headers=headers)
            assert g.status_code == 200
            assert g.json()["standing_constraints"]["kitchen_mode"] == "none"
            assert g.json()["standing_constraints"]["no_fridge"] is True
        finally:
            client.delete("/api/me", headers=headers)
