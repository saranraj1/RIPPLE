from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes.common import _sign_session_token
from app.context.events import append_event, to_local_date
from app.db.models import Base, Event, Food, FoodNutrient, Interpretation, Profile, User
from app.db.seed import seed_exercises, seed_foods, utc_now_iso
from app.db.session import get_db
from app.main import app
from app.nutrition.calculator import calculate_day_nutrition
from app.nutrition.recommendations import suggest_mess_addons


@pytest.fixture()
def test_env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    db = TestingSession()
    seed_foods(db)
    seed_exercises(db)

    user = User(
        id=f"usr_{uuid.uuid4().hex[:12]}",
        label="Test User",
        is_synthetic=False,
        created_at=utc_now_iso(),
    )
    profile = Profile(
        user_id=user.id,
        age=21,
        height_cm=175.0,
        weight_kg=70.0,
        goal="muscle_gain",
        diet_type="vegetarian",
        allergens_json="[]",
        experience_level="beginner",
        preferred_language="en-IN",
        standing_constraints_json=json.dumps(
            {"time_min": 30, "dinner_budget_inr": 150.0, "gym_ok": True, "equipment": ["gym_full"]}
        ),
    )
    db.add_all([user, profile])
    db.commit()

    client = TestClient(app)
    token = _sign_session_token(user.id)
    headers = {"Authorization": f"Bearer {token}"}
    try:
        yield client, db, user, headers
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_bug1_model_validator_returns_422_not_500(test_env):
    """@model_validator ValueError in ProfileUpdateRequest must return HTTP 422 cleanly."""
    client, _db, _user, headers = test_env
    res = client.patch("/api/me/profile", headers=headers, json={"label": "   "})
    assert res.status_code == 422
    body = res.json()
    assert "detail" in body and isinstance(body["detail"], list)


@pytest.mark.parametrize("bad_servings", [0, 0.0, False, True, -1.5, float("nan"), float("inf")])
def test_bug2_custom_label_zero_or_invalid_servings_not_coerced(test_env, bad_servings):
    """0/0.0/bool/negative/non-finite servings_eaten must be rejected into unresolved_items."""
    _client, db, user, _headers = test_env
    today_iso = to_local_date(datetime.now(timezone.utc)).isoformat()
    ev_payload = {
        "items": [
            {
                "name_as_said": "Test Bar",
                "product_name": "Test Bar",
                "serving_size_g": 50.0,
                "basis": "per_serving",
                "servings_eaten": bad_servings,
                "custom_nutrients": {"protein_g": 20.0, "carbs_g": 15.0, "fat_g": 5.0},
            }
        ]
    }
    db.add(
        Event(
            id=f"evt_{uuid.uuid4().hex[:12]}",
            user_id=user.id,
            event_type="meal_logged",
            payload_json=json.dumps(ev_payload),
            provenance="user_stated",
            occurred_at=datetime.now(timezone.utc).isoformat(),
            created_at=utc_now_iso(),
        )
    )
    db.commit()

    calc = calculate_day_nutrition(db, user.id, today_iso)
    assert "Test Bar" in calc["unresolved_items"]
    protein_row = calc["nutrients"]["protein_g"]
    assert protein_row["lower_bound"] is None or protein_row["lower_bound"] == 0.0


def test_bug9_confirm_interpretation_uses_stored_nutrition_label(test_env):
    """When body.nutrition_label is None and meal_items is empty, confirm falls back to stored label."""
    client, db, user, headers = test_env
    stored_nl = {
        "kind": "nutrition_label",
        "product_name": "Greek Yogurt Cup",
        "serving_size_g": 100.0,
        "basis": "per_100g",
        "kcal": 95.0,
        "protein_g": 10.0,
        "carbs_g": 4.0,
        "fat_g": 4.0,
        "servings_eaten": 1.0,
    }
    interp = Interpretation(
        id=f"int_{uuid.uuid4().hex[:12]}",
        user_id=user.id,
        raw_text="Greek Yogurt Cup 100g protein 10g",
        proposal_json=json.dumps({}),
        resolved_json=json.dumps({"nutrition_label": stored_nl}),
        status="pending",
        latency_ms=10,
        created_at=utc_now_iso(),
    )
    db.add(interp)
    db.commit()

    res = client.post(
        f"/api/interpret/{interp.id}/confirm",
        headers=headers,
        json={"edited_proposal": {"meal_items": [], "constraints": [], "readiness": {}}},
    )
    assert res.status_code == 200
    assert len(res.json().get("events_created", [])) == 1

    ev = db.scalars(
        select(Event).where(Event.user_id == user.id, Event.event_type == "meal_logged")
    ).first()
    assert ev is not None
    payload = json.loads(ev.payload_json)
    assert payload["items"][0]["product_name"] == "Greek Yogurt Cup"


def test_bug9_confirm_interpretation_rejects_invalid_stored_label(test_env):
    client, db, user, headers = test_env
    interp = Interpretation(
        id=f"int_{uuid.uuid4().hex[:12]}",
        user_id=user.id,
        raw_text="bad label",
        proposal_json=json.dumps({}),
        resolved_json=json.dumps({"nutrition_label": {"kind": "nutrition_label", "serving_size_g": -5}}),
        status="pending",
        latency_ms=10,
        created_at=utc_now_iso(),
    )
    db.add(interp)
    db.commit()

    res = client.post(
        f"/api/interpret/{interp.id}/confirm",
        headers=headers,
        json={"edited_proposal": {"meal_items": [], "constraints": [], "readiness": {}}},
    )
    assert res.status_code == 422


def test_bug10_last_logged_skips_incomplete_and_strips_exercise_id(test_env):
    """get_last_logged_exercises must ignore completed=False and strip whitespace on exercise_id."""
    client, db, user, headers = test_env
    # Older completed set with padded id
    append_event(
        db,
        user_id=user.id,
        event_type="workout_logged",
        payload={"exercise_id": "  pushup  ", "set_num": 1, "reps": 12, "weight_kg": 0, "completed": True},
        provenance="user_stated",
        occurred_at="2026-12-20T10:00:00+00:00",
    )
    # Newer incomplete set — must be skipped
    append_event(
        db,
        user_id=user.id,
        event_type="workout_logged",
        payload={"exercise_id": "pushup", "set_num": 2, "reps": 5, "weight_kg": 99, "completed": False},
        provenance="user_stated",
        occurred_at="2026-12-21T10:00:00+00:00",
    )
    db.commit()

    res = client.get("/api/exercise/last-logged", headers=headers)
    assert res.status_code == 200
    items = res.json()["items"]
    assert "pushup" in items
    assert "  pushup  " not in items
    assert items["pushup"]["reps"] == 12
    assert items["pushup"]["weight_kg"] == 0.0


def test_bug12_equipment_min_length_and_gym_ok_reconciliation(test_env):
    """Empty equipment list is rejected (422); updating equipment reconciles gym_ok."""
    client, _db, _user, headers = test_env

    bad = client.patch("/api/me/profile", headers=headers, json={"equipment": []})
    assert bad.status_code == 422

    # Dropping gym_full without specifying gym_ok must set gym_ok=False
    r1 = client.patch("/api/me/profile", headers=headers, json={"equipment": ["bodyweight"]})
    assert r1.status_code == 200
    assert r1.json()["profile"]["standing_constraints"]["gym_ok"] is False

    # Adding gym_full without specifying gym_ok must set gym_ok=True
    r2 = client.patch("/api/me/profile", headers=headers, json={"equipment": ["dumbbells", "gym_full"]})
    assert r2.status_code == 200
    assert r2.json()["profile"]["standing_constraints"]["gym_ok"] is True


def test_bug27_diet_tags_whitespace_and_case_normalized(test_env):
    """diet_tags with whitespace/uppercase like ' Egg ' must still be filtered for vegetarian."""
    _client, db, user, _headers = test_env
    food = Food(
        id="weird_egg_tag_food",
        name="Weird Egg Tag Food",
        category="protein",
        serving_unit="100g",
        grams_per_unit=100.0,
        approx_price_inr=10.0,
        diet_tags_json=json.dumps(["  Egg ", "  ", 123]),
        source_name="test",
        source_version="1.0",
    )
    db.add(food)
    db.add(
        FoodNutrient(
            food_id=food.id,
            nutrient_code="protein_g",
            per_100g=50.0,
            source_name="test",
            source_version="1.0",
        )
    )
    db.commit()

    addons = suggest_mess_addons(db, user.id, set())
    addon_ids = {a["food_id"] for a in addons}
    assert "weird_egg_tag_food" not in addon_ids
