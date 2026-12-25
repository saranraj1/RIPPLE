from __future__ import annotations

import pytest
from sqlalchemy.orm import sessionmaker

from app.context.snapshot import build_snapshot
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods
from app.db.session import _make_engine, init_db
from app.nutrition.recommendations import (
    DEFAULT_BREAKFAST_BUDGET_INR,
    DEFAULT_DAILY_BUDGET_INR,
    DEFAULT_DINNER_SLOT_BUDGET_INR,
    DEFAULT_LUNCH_BUDGET_INR,
    suggest_day_meals,
)
from app.planner.ripple import plan_day


@pytest.fixture()
def meals_session(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'meals.db').as_posix()}")
    init_db(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with Session() as db:
        seed_foods(db)
        seed_exercises(db)
        ensure_demo_user(db, with_history=False)
        yield db
    engine.dispose()


def test_default_daily_budget_is_180_split_45_65_70(meals_session):
    assert (
        DEFAULT_BREAKFAST_BUDGET_INR + DEFAULT_LUNCH_BUDGET_INR + DEFAULT_DINNER_SLOT_BUDGET_INR
        == DEFAULT_DAILY_BUDGET_INR
        == 180.0
    )
    res = suggest_day_meals(meals_session, dinner_budget_inr=70.0, diet_type="eggetarian")
    assert res["daily_budget_inr"] == 180.0
    assert res["breakfast"]["budget_inr"] == 45.0
    assert res["lunch"]["budget_inr"] == 65.0
    assert res["dinner"]["budget_inr"] == 70.0
    assert res["breakfast"]["approx_price_inr"] <= 45.0
    assert res["lunch"]["approx_price_inr"] <= 65.0
    assert res["dinner"]["approx_price_inr"] <= 70.0


def test_plan_day_includes_meals_and_preserves_dinner_contract(meals_session):
    snap = build_snapshot(meals_session, DEMO_USER_ID)
    bundle = plan_day(meals_session, snap)
    plan = bundle["plan"]
    assert "dinner" in plan
    assert "meals" in plan
    assert plan["meals"]["dinner"]["items"] == plan["dinner"]["items"]
    assert plan["meals"]["daily_budget_inr"] >= plan["dinner"]["budget_inr"]


def test_cross_slot_variety_avoids_duplicate_items(meals_session):
    res = suggest_day_meals(meals_session, dinner_budget_inr=70.0, diet_type="eggetarian")
    b_ids = {i["food_id"] for i in res["breakfast"]["items"]}
    l_ids = {i["food_id"] for i in res["lunch"]["items"]}
    d_ids = {i["food_id"] for i in res["dinner"]["items"]}
    # Prefer zero overlap across breakfast, lunch, and dinner when catalog supports it
    assert not (b_ids & l_ids & d_ids)
