from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.db.models import FoodNutrient, UserFoodPriceOverride
from app.db.seed import seed_exercises, seed_foods
from app.db.session import SessionLocal, init_db
from app.main import app
from app.nutrition.pantry import _FORBIDDEN_NON_FULL_WORDS_RE


def _register_user(client: TestClient, **overrides) -> dict[str, str]:
    uname = f"pantry_{uuid.uuid4().hex[:8]}"
    payload = {
        "username": uname,
        "password": "TestPassword!123",
        "label": "Pantry User",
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


def test_pantry_recipe_totals_price_override_and_null_not_zero():
    init_db()
    with SessionLocal() as db:
        seed_foods(db)
        seed_exercises(db)
        client = TestClient(app)
        u = _register_user(client)

        # Override boiled egg price and verify user_price_map is honored
        db.add(
            UserFoodPriceOverride(
                user_id=u["user_id"],
                food_id="egg_boiled",
                approx_price_inr=14.0,
                updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
        )
        # Ensure sattu_drink fibre_g is NULL (if absent/null) stays NULL when queried solo
        sattu_fibre = db.get(FoodNutrient, ("sattu_drink", "fibre_g"))
        orig_fibre = sattu_fibre.per_100g if sattu_fibre else None
        if sattu_fibre is not None:
            sattu_fibre.per_100g = None
        db.commit()

        try:
            r = client.post(
                "/api/nutrition/pantry-recipe",
                headers=_auth_headers(u),
                json={"items": ["sattu_drink"], "kitchen_mode": "none", "occasion": "snack"},
            )
            # sattu_drink id might not resolve by raw underscore; try exact name
            r2 = client.post(
                "/api/nutrition/pantry-recipe",
                headers=_auth_headers(u),
                json={"items": ["Roasted Chana Sattu Drink"], "kitchen_mode": "none", "occasion": "snack"},
            )
            assert r2.status_code == 200, r2.text
            d2 = r2.json()
            assert len(d2["resolved_items"]) == 1
            assert d2["totals"]["fibre_g"] is None
            assert d2["totals"]["coverage_pct"]["fibre_g"] == 0

            r_egg = client.post(
                "/api/nutrition/pantry-recipe",
                headers=_auth_headers(u),
                json={"items": ["boiled egg", "banana"], "kitchen_mode": "none", "occasion": "post_workout"},
            )
            assert r_egg.status_code == 200, r_egg.text
            data = r_egg.json()
            assert len(data["resolved_items"]) == 2
            egg_item = next(it for it in data["resolved_items"] if it["food_id"] == "egg_boiled")
            assert egg_item["approx_price_inr"] == 14.0
            assert egg_item["price_source"] == "user_override"
            assert data["totals"]["protein_g"] is not None and data["totals"]["protein_g"] > 0
            assert data["recipe_source"] == "deterministic"
            assert data["latency_ms"] == 0
            assert r.status_code == 200
        finally:
            if sattu_fibre is not None:
                sattu_fibre.per_100g = orig_fibre
                db.commit()


def test_pantry_recipe_unresolved_items_excluded():
    init_db()
    with SessionLocal() as db:
        seed_foods(db)
    client = TestClient(app)
    u = _register_user(client)

    r = client.post(
        "/api/nutrition/pantry-recipe",
        headers=_auth_headers(u),
        json={"items": ["banana", "xyz_mystery_protein_bar"], "kitchen_mode": "none", "occasion": "snack"},
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert len(d["resolved_items"]) == 1
    assert d["resolved_items"][0]["food_id"] == "banana"
    assert len(d["unresolved_items"]) == 1
    assert d["unresolved_items"][0]["name"] == "xyz_mystery_protein_bar"
    assert "Unknown (excluded from totals)" in d["unresolved_items"][0]["status"]


def test_pantry_recipe_allergen_warning_triggers():
    init_db()
    with SessionLocal() as db:
        seed_foods(db)
    client = TestClient(app)
    u = _register_user(client, allergens=["dairy"])

    r = client.post(
        "/api/nutrition/pantry-recipe",
        headers=_auth_headers(u),
        json={"items": ["milk", "banana"], "kitchen_mode": "none", "occasion": "breakfast"},
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert len(d["allergen_warnings"]) >= 1
    assert "dairy" in d["allergen_warnings"][0].lower()


def test_pantry_recipe_no_stove_words_in_none_and_kettle():
    init_db()
    with SessionLocal() as db:
        seed_foods(db)
    client = TestClient(app)
    u = _register_user(client)

    for mode in ("none", "kettle"):
        r = client.post(
            "/api/nutrition/pantry-recipe",
            headers=_auth_headers(u),
            json={"items": ["milk", "banana", "oats"], "kitchen_mode": mode, "occasion": "breakfast"},
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert 2 <= len(d["prep_steps"]) <= 4
        combined = " ".join(
            [d["title"]] + [f"{s['title']} {s['detail']}" for s in d["prep_steps"]]
        )
        assert not _FORBIDDEN_NON_FULL_WORDS_RE.search(combined), (
            f"Forbidden stove/fry/roast word found in mode={mode}: {combined}"
        )


def test_pantry_recipe_rejects_extra_fields_and_over_6_items():
    init_db()
    client = TestClient(app)
    u = _register_user(client)

    r_extra = client.post(
        "/api/nutrition/pantry-recipe",
        headers=_auth_headers(u),
        json={"items": ["banana"], "kitchen_mode": "none", "sneaky": True},
    )
    assert r_extra.status_code == 422

    r_too_many = client.post(
        "/api/nutrition/pantry-recipe",
        headers=_auth_headers(u),
        json={
            "items": ["milk", "banana", "oats", "curd", "apple", "guava", "orange"],
            "kitchen_mode": "none",
        },
    )
    assert r_too_many.status_code == 422


def test_pantry_recipe_rejects_llm_stove_leak_and_falls_back(monkeypatch):
    init_db()
    with SessionLocal() as db:
        seed_foods(db)
    client = TestClient(app)
    u = _register_user(client, consent_sarvam=True)

    # Enable simulated live mode & return an LLM response that illegally says "pan" / "fry"
    from app.nutrition import pantry as pantry_mod

    monkeypatch.setattr(pantry_mod.settings, "sarvam_mode", lambda: "live")

    async def _fake_chat_json(*args, **kwargs):
        return {
            "content": json.dumps(
                {
                    "title": "Pan-Fried Banana Bowl",
                    "prep_steps": [
                        {"step": 1, "title": "Heat pan", "detail": "Fry banana in a hot pan.", "minutes": 3},
                        {"step": 2, "title": "Serve", "detail": "Serve warm.", "minutes": 1},
                    ],
                }
            ),
            "latency_ms": 222.0,
        }

    monkeypatch.setattr(pantry_mod, "chat_json", _fake_chat_json)

    r = client.post(
        "/api/nutrition/pantry-recipe",
        headers=_auth_headers(u),
        json={"items": ["banana", "milk"], "kitchen_mode": "kettle", "occasion": "breakfast"},
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["recipe_source"] == "deterministic"
    combined = " ".join([d["title"]] + [f"{s['title']} {s['detail']}" for s in d["prep_steps"]])
    assert not _FORBIDDEN_NON_FULL_WORDS_RE.search(combined)
