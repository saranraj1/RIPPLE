from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.context.events import append_event
from app.context.snapshot import build_snapshot
from app.core.config import settings
from app.db.models import Food, FoodNutrient, Interpretation, Profile, User
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods
from app.db.session import _make_engine, get_db, init_db
from app.exercise.planner import build_workout_session
from app.exercise.readiness import assess_readiness
from app.interpret.onboarding import extract_onboarding_profile
from app.main import app
from app.nutrition.recommendations import suggest_budget_meals
from app.planner.templates import build_tamil_summary
from app.sarvam.prism import triage_input_with_prism


@pytest.fixture()
def reg_ctx(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'reg.db').as_posix()}")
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
        seed_exercises(db)
        ensure_demo_user(db, with_history=False)
    with TestClient(app) as client:
        yield client, Session
    app.dependency_overrides.clear()
    engine.dispose()


def test_document_parse_no_model_kwarg_and_dict_resolved_json(reg_ctx, monkeypatch):
    client, Session = reg_ctx
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")
    # Accept consent for demo user
    client.post("/api/consent", json={"accepted": True})

    from app.interpret.schemas import MealItemProposal, RippleExtractionProposal

    fake_proposal = RippleExtractionProposal(
        meal_items=[MealItemProposal(name_as_said="idli", qty=2, unit="piece", slot="breakfast")]
    )
    with (
        patch("app.api.routes.voice.parse_document_with_sarvam", new_callable=AsyncMock) as mock_doc,
        patch("app.api.routes.voice.extract_proposal", new_callable=AsyncMock) as mock_ext,
    ):
        mock_doc.return_value = {"job_id": "job_123", "status": "completed", "text": "2 idli"}
        mock_ext.return_value = {"ok": True, "proposal": fake_proposal, "latency_ms": 10.0, "attempts": 1}
        res = client.post(
            "/api/document/parse",
            files={"file": ("menu.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
            data={"language_code": "en-IN"},
        )
    assert res.status_code == 200
    body = res.json()
    interp_id = body["interpretation_id"]
    with Session() as db:
        row = db.get(Interpretation, interp_id)
        assert row is not None
        parsed = json.loads(row.resolved_json)
        assert isinstance(parsed, dict)
        assert "meal_items" in parsed


def test_session_me_preserves_authenticated_user(reg_ctx):
    client, _ = reg_ctx
    reg = client.post(
        "/api/auth/register",
        json={"username": "me_check", "password": "strong_password", "label": "Me Check"},
    )
    assert reg.status_code == 200
    tok = reg.json()["session_token"]
    uid = reg.json()["user_id"]
    res = client.get("/api/session/me", headers={"Authorization": f"Bearer {tok}"})
    assert res.status_code == 200
    assert res.json()["user_id"] == uid


def test_inferred_constraint_does_not_override_standing_profile(reg_ctx):
    _, Session = reg_ctx
    with Session() as db:
        prof = db.get(Profile, DEMO_USER_ID)
        assert prof is not None
        prof.standing_constraints_json = json.dumps({"time_min": 45, "dinner_budget_inr": 100.0, "gym_ok": True})
        db.commit()
        append_event(
            db,
            user_id=DEMO_USER_ID,
            event_type="constraint_set",
            payload={"type": "time_min", "value": 90, "scope": "inferred"},
            provenance="system_inferred",
        )
        db.commit()
        snap = build_snapshot(db, DEMO_USER_ID)
        assert snap.constraints.time_min == 45


def test_red_readiness_never_falls_through_without_mobility_flow(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'empty_ex.db').as_posix()}")
    init_db(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        res = build_workout_session(
            db,
            goal="muscle_gain",
            experience_level="beginner",
            available_time_min=45,
            gym_ok=True,
            equipment=["gym_full"],
            readiness_level="red",
            sore_regions=set(),
            pain_items=[{"region": "knee"}],
        )
        assert res["items"] == []
        assert "Recovery" in res["focus"]
    engine.dispose()


def test_recommendations_nan_budget_and_null_macros(reg_ctx):
    _, Session = reg_ctx
    with Session() as db:
        nan_res = suggest_budget_meals(db, budget_inr=math.nan, diet_type="eggetarian")
        assert nan_res["budget_shortfall"] is True
        assert nan_res["items"] == []

        unk_res = suggest_budget_meals(db, budget_inr=100.0, diet_type="pescatarian")
        assert unk_res["unknown_diet_type"] is True


def test_tamil_summary_handles_budget_shortfall():
    msg = build_tamil_summary(
        {"dinner_price_inr": {"from": 100.0, "to": 0.0}},
        "green",
        {"dinner": {"items": [], "approx_price_inr": 0.0, "budget_inr": 5.0, "budget_shortfall": True}},
    )
    assert "0 rupees" not in msg
    assert "₹5" in msg


def test_readiness_handles_invalid_soreness_and_empty_pain_region(reg_ctx):
    _, Session = reg_ctx
    with Session() as db:
        snap = build_snapshot(db, DEMO_USER_ID)
        snap.readiness.soreness = [{"region": "legs", "level": "not_a_number"}]
        r = assess_readiness(snap)
        assert r["level"] == "amber"
        snap.readiness.pain = [{"region": ""}]
        rp = assess_readiness(snap)
        assert rp["level"] == "red"
        assert "pain flag (joint)" in rp["reasons"]


@pytest.mark.asyncio
async def test_onboarding_preserves_indic_allergens():
    with patch("app.interpret.onboarding.chat_json", new_callable=AsyncMock) as mock_llm:
        mock_llm.return_value = {
            "content": json.dumps({"allergens": ["வேர்க்கடலை", "peanuts"], "dinner_budget_inr": 0}),
            "latency_ms": 12.0,
        }
        res = await extract_onboarding_profile("test")
    assert res["ok"] is True
    assert "வேர்க்கடலை" in res["proposal"]["allergens"]
    assert "" not in res["proposal"]["allergens"]
    assert res["proposal"]["dinner_budget_inr"] == 0.0


@pytest.mark.asyncio
async def test_prism_malformed_noul_falls_back(monkeypatch):
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")
    fake_resp = type("Resp", (), {"json": lambda self: {"answers": {"pain_risk": {"noul": None}}}})()
    with patch("app.sarvam.prism.sarvam_request", new_callable=AsyncMock, return_value=fake_resp):
        res = await triage_input_with_prism("my knee hurts")
    assert res["source"] == "deterministic_fallback"
    assert res["pain_risk"] is True
