from __future__ import annotations

import pytest
from sqlalchemy.orm import sessionmaker

from app.db.seed import seed_foods
from app.db.session import _make_engine, init_db
from app.interpret.food_resolver import resolve_meal_items


@pytest.fixture()
def db_session(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'res.db').as_posix()}")
    init_db(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with Session() as db:
        seed_foods(db)
        yield db
    engine.dispose()


@pytest.mark.asyncio
async def test_exact_tamil_alias_and_phonetic_rapidfuzz(db_session):
    res = await resolve_meal_items(
        db_session,
        [
            {"name_as_said": "இட்லி", "qty": 3, "unit": None, "slot": "breakfast"},
            {"name_as_said": "Champaar", "qty": 1, "unit": None, "slot": "breakfast"},
            {"name_as_said": "xyzunknownfood", "qty": 1, "unit": None, "slot": "lunch"},
        ],
        allow_transliterate=False,
    )
    assert res[0]["status"] == "resolved"
    assert res[0]["food_id"] == "idli"
    assert res[1]["status"] == "resolved"
    assert res[1]["food_id"] == "sambar"
    assert res[2]["status"] == "unresolved"
    assert res[2]["food_id"] is None


@pytest.mark.asyncio
async def test_compound_split_rice_dal_curd(db_session):
    res = await resolve_meal_items(
        db_session,
        [{"name_as_said": "rice dal curd", "qty": None, "unit": None, "slot": "lunch"}],
        allow_transliterate=False,
    )
    ids = [item["food_id"] for item in res]
    assert ids == ["cooked_rice", "dal", "curd"]
    assert all(item["qty"] is None for item in res)


@pytest.mark.asyncio
async def test_milk_alias_resolves_without_ambiguity(db_session):
    res = await resolve_meal_items(
        db_session,
        [{"name_as_said": "milk", "qty": 1, "unit": "glass", "slot": "breakfast"}],
        allow_transliterate=False,
    )
    assert res[0]["status"] == "resolved"
    assert res[0]["food_id"] == "milk"


@pytest.mark.asyncio
async def test_expanded_high_value_tamil_and_gym_aliases(db_session):
    res = await resolve_meal_items(
        db_session,
        [
            {"name_as_said": "அடை", "qty": 2, "unit": None, "slot": "breakfast"},
            {"name_as_said": "சுண்டல்", "qty": 1, "unit": None, "slot": "snack"},
            {"name_as_said": "whey", "qty": 1, "unit": "scoop", "slot": "snack"},
            {"name_as_said": "கடலை மிட்டாய்", "qty": 1, "unit": None, "slot": "snack"},
        ],
        allow_transliterate=False,
    )
    assert [r["food_id"] for r in res] == ["adai", "sundal", "whey_protein", "groundnut_chikki"]
    assert all(r["status"] == "resolved" for r in res)
