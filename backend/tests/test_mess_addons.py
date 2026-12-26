from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Base, Food, FoodNutrient, Profile, User, UserFoodPriceOverride
from app.nutrition.recommendations import suggest_mess_addons


def _make_db() -> Session:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)()


def _seed_foods(db: Session) -> None:
    items = [
        ("egg_boiled", "Boiled Egg", "egg", ["egg"], "egg", 50.0, 12.0, 12.6),
        ("curd", "Curd", "dairy", ["dairy", "veg"], "bowl", 100.0, 15.0, 3.5),
        ("roasted_chana", "Roasted Chana", "legume", ["veg"], "handful", 30.0, 10.0, 20.0),
        ("peanut_bowl", "Peanuts", "nuts_seeds", ["nuts", "veg"], "handful", 30.0, 12.0, 26.0),
        ("mystery_null", "Mystery Dish", "hostel_meal", ["veg"], "serving", 100.0, 8.0, None),
        ("chicken_curry", "Chicken Curry", "meat_fish", ["meat"], "bowl", 150.0, 25.0, 18.0),
    ]
    for fid, name, cat, tags, unit, grams, price, prot in items:
        db.add(
            Food(
                id=fid,
                name=name,
                category=cat,
                diet_tags_json=json.dumps(tags),
                serving_unit=unit,
                grams_per_unit=grams,
                approx_price_inr=price,
                price_source="manual_estimate",
                source_name="test",
                source_version="1",
            )
        )
        db.add(
            FoodNutrient(
                food_id=fid,
                nutrient_code="protein_g",
                per_100g=prot,
                source_name="test",
                source_version="1",
            )
        )
    db.commit()


def test_mess_addons_respects_veg_normalization_allergens_and_null() -> None:
    db = _make_db()
    _seed_foods(db)
    db.add(User(id="u_veg", label="Test Veg", is_synthetic=False, created_at="2026-01-01T00:00:00+00:00"))
    db.add(
        Profile(
            user_id="u_veg",
            goal="general_fitness",
            diet_type="veg",  # must normalize to "vegetarian"
            allergens_json=json.dumps(["nuts"]),
            experience_level="beginner",
            standing_constraints_json="{}",
        )
    )
    db.commit()

    addons = suggest_mess_addons(db, "u_veg", existing_food_ids={"curd"}, max_price_inr=30.0, limit=3)
    ids = [a["food_id"] for a in addons]
    assert "egg_boiled" not in ids  # vegetarian excludes egg
    assert "chicken_curry" not in ids  # vegetarian excludes meat
    assert "peanut_bowl" not in ids  # allergen excluded
    assert "curd" not in ids  # already scanned item excluded
    assert "mystery_null" not in ids  # NULL protein_g never coerced to 0
    assert ids == ["roasted_chana"]
    assert addons[0]["note"] == "Approximate price — user editable."


def test_mess_addons_uses_user_price_override() -> None:
    db = _make_db()
    _seed_foods(db)
    db.add(User(id="u_egg", label="Test Egg", is_synthetic=False, created_at="2026-01-01T00:00:00+00:00"))
    db.add(
        Profile(
            user_id="u_egg",
            goal="muscle_gain",
            diet_type="eggetarian",
            allergens_json=json.dumps(["nuts"]),
            experience_level="beginner",
            standing_constraints_json="{}",
        )
    )
    # Override Boiled Egg price to ₹6 -> protein/rupee doubles (6.3g / ₹6 = 1.05 > roasted_chana 0.6)
    db.add(
        UserFoodPriceOverride(
            user_id="u_egg",
            food_id="egg_boiled",
            approx_price_inr=6.0,
            updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
    )
    db.commit()

    addons = suggest_mess_addons(db, "u_egg", existing_food_ids=set(), max_price_inr=30.0, limit=3)
    assert addons[0]["food_id"] == "egg_boiled"
    assert addons[0]["approx_price_inr"] == 6.0
    assert addons[0]["protein_per_inr"] == round(6.3 / 6.0, 3)


def test_mess_addons_fail_closed_on_unknown_diet() -> None:
    db = _make_db()
    _seed_foods(db)
    db.add(User(id="u_unk", label="Unknown Diet", is_synthetic=False, created_at="2026-01-01T00:00:00+00:00"))
    db.add(
        Profile(
            user_id="u_unk",
            goal="general_fitness",
            diet_type="paleo_unknown",
            allergens_json="[]",
            experience_level="beginner",
            standing_constraints_json="{}",
        )
    )
    db.commit()

    assert suggest_mess_addons(db, "u_unk", set()) == []
