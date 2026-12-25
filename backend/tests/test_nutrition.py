from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy.orm import sessionmaker

from app.context.events import append_event
from app.db.models import DayStatus, Food
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_foods
from app.db.session import _make_engine, init_db
from app.nutrition.assessment import assess_nutrition_window
from app.nutrition.calculator import calculate_day_nutrition


@pytest.fixture()
def db_session(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'nutr.db').as_posix()}")
    init_db(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with Session() as db:
        seed_foods(db)
        ensure_demo_user(db, with_history=False)
        yield db
    engine.dispose()


def test_seed_has_at_least_50_foods(db_session):
    assert db_session.query(Food).count() >= 50


def test_null_nutrients_stay_null_and_coverage_is_accurate(db_session):
    today = date.today().isoformat()
    # Milk Tea has iron_mg = None (NULL != 0); Idli has iron_mg = 0.8 per 100g (40g => 0.32 mg)
    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="meal_logged",
        payload={
            "items": [
                {"name_as_said": "idli", "food_id": "idli", "qty": 1, "unit": "piece", "slot": "breakfast"},
                {"name_as_said": "tea", "food_id": "tea_milk", "qty": 1, "unit": "cup", "slot": "breakfast"},
                {"name_as_said": "mystery dish", "food_id": None, "qty": 1, "unit": "plate", "slot": "lunch"},
            ]
        },
        occurred_at=f"{today}T08:00:00+00:00",
    )
    db_session.commit()

    res = calculate_day_nutrition(db_session, DEMO_USER_ID, today)
    assert res["total_mass_g"] == 190.0  # 40g idli + 150g tea; mystery excluded
    assert res["unresolved_items"] == ["mystery dish"]
    # Iron only known on idli (40 / 190 = 21.1%)
    iron = res["nutrients"]["iron_mg"]
    assert round(iron["lower_bound"], 2) == 0.3
    assert iron["coverage_pct"] == 21.1
    # Vitamin A is NULL on BOTH idli and tea_milk -> MUST remain None, never 0
    assert res["nutrients"]["vit_a_mcg"]["lower_bound"] is None
    assert res["nutrients"]["vit_a_mcg"]["coverage_pct"] == 0.0
    # Non-assessable nutrients always flagged
    codes = {n["code"] for n in res["non_assessable"]}
    assert codes == {"vit_b12_mcg", "vit_d_mcg"}


def test_incomplete_days_never_count_as_zero_and_no_clinical_words(db_session):
    today = date.today()
    db_session.add(DayStatus(user_id=DEMO_USER_ID, date=today.isoformat(), is_complete=True, marked_by="user"))
    db_session.commit()

    assess = assess_nutrition_window(db_session, DEMO_USER_ID, end_date=today, days=7)
    assert assess["complete_days"] == 1
    assert assess["patterns"]["protein_g"]["status"] == "insufficient_logging"
    assert assess["patterns"]["protein_g"]["avg_lower_bound"] is None

    blob = str(assess).lower()
    for banned in ("deficient", "deficiency", "anemic"):
        assert banned not in blob


def test_vegan_filter_and_nan_qty_guard(db_session):
    from app.nutrition.recommendations import suggest_budget_meals

    vegan = suggest_budget_meals(db_session, budget_inr=120, diet_type="vegan")
    for item in vegan["items"]:
        assert item["food_id"] not in {"egg_boiled", "egg_podimas", "egg_omelette", "curd", "milk", "chicken_curry"}

    today = date.today().isoformat()
    append_event(
        db_session,
        user_id=DEMO_USER_ID,
        event_type="meal_logged",
        payload={
            "items": [
                {"name_as_said": "bad qty", "food_id": "idli", "qty": "not-a-number", "slot": "breakfast"},
                {"name_as_said": "good idli", "food_id": "idli", "qty": 2, "slot": "breakfast"},
            ]
        },
        occurred_at=f"{today}T08:00:00+00:00",
    )
    db_session.commit()
    res = calculate_day_nutrition(db_session, DEMO_USER_ID, today)
    assert res["logged_item_count"] == 1
    assert res["total_mass_g"] == 80.0
    assert res["unresolved_items"] == ["bad qty"]


def test_budget_dinner_includes_solid_mains_and_caps_dairy(db_session):
    from app.nutrition.recommendations import suggest_budget_meals

    dinner = suggest_budget_meals(
        db_session,
        budget_inr=70,
        diet_type="eggetarian",
        priority_nutrients=["protein_g", "calcium_mg"],
    )
    assert dinner["approx_price_inr"] <= 70.0
    assert len(dinner["items"]) >= 2
    dairy = [i for i in dinner["items"] if i["food_id"] in {"milk", "curd", "buttermilk"}]
    solid = [i for i in dinner["items"] if i["food_id"] not in {"milk", "curd", "buttermilk"}]
    assert len(solid) >= 1
    assert len(dairy) <= 1
    for item in dinner["items"]:
        assert item["food_id"] not in {"oats_porridge", "tea_milk", "banana", "apple", "orange", "poha"}


def test_editable_food_price_persists_and_updates_budget_math(tmp_path):
    from fastapi.testclient import TestClient
    from app.db.session import get_db
    from app.main import app

    engine = _make_engine(f"sqlite:///{(tmp_path / 'price.db').as_posix()}")
    init_db(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    def _override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override
    with Session() as db:
        seed_foods(db)
        ensure_demo_user(db, with_history=False)
    with TestClient(app) as client:
        res = client.patch("/api/foods/idli/price", json={"approx_price_inr": 18})
        assert res.status_code == 200
        assert res.json()["approx_price_inr"] == 18.0
        assert res.json()["price_source"] == "user_override"

        # Invalid price rejected
        bad = client.patch("/api/foods/idli/price", json={"approx_price_inr": -5})
        assert bad.status_code == 422

        # Missing food returns 404
        miss = client.patch("/api/foods/nonexistent/price", json={"approx_price_inr": 10})
        assert miss.status_code == 404
    app.dependency_overrides.clear()
    engine.dispose()
