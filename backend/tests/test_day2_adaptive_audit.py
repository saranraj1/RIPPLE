from __future__ import annotations

import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.context.events import to_local_date
from app.core.config import settings
from app.db.models import Event, Interpretation, Plan, Profile
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods, utc_now_iso
from app.db.session import _make_engine, get_db, init_db
from app.interpret.schemas import (
    ConstraintProposal,
    ReadinessProposal,
    RippleExtractionProposal,
    SorenessItem,
)
from app.main import app
from app.sarvam.prism import deterministic_triage_fallback


@pytest.fixture()
def audit_ctx(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'day2_audit.db').as_posix()}")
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
        prof = db.get(Profile, DEMO_USER_ID)
        assert prof is not None
        prof.age = 21
        prof.height_cm = 175.0
        prof.weight_kg = 68.0
        prof.goal = "muscle_gain"
        prof.diet_type = "eggetarian"
        prof.allergens_json = json.dumps(["nuts"])
        prof.standing_constraints_json = json.dumps(
            {
                "time_min": 60,
                "dinner_budget_inr": 100.0,
                "gym_ok": True,
                "equipment": ["gym_full", "dumbbells", "bodyweight"],
                "preferred_exercises": [],
            }
        )
        prof.consent_sarvam_at = utc_now_iso()
        db.commit()
    with TestClient(app) as client:
        yield client, Session
    app.dependency_overrides.clear()
    engine.dispose()


def test_permissions_policy_allows_same_origin_camera(audit_ctx):
    client, _ = audit_ctx
    res = client.get("/api/health")
    assert res.status_code == 200
    policy = res.headers.get("permissions-policy", "")
    assert "camera=(self)" in policy
    assert "microphone=(self)" in policy
    assert "geolocation=()" in policy


def test_student_adaptive_scenario_reject_and_confirm(audit_ctx, monkeypatch):
    """60m/8h/no pain/₹100 -> 30m/5h/leg soreness/₹70 with reject & single confirm."""
    client, Session = audit_ctx
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")

    # Seed baseline readiness: 8h sleep, no pain
    r_base_ready = client.post(
        "/api/readiness",
        json={"sleep_hours": 8.0, "soreness": [], "pain": []},
    )
    assert r_base_ready.status_code == 200
    base_plan = r_base_ready.json()["plan"]
    base_dur = base_plan["workout"]["estimated_min"]
    assert base_plan["dinner"]["budget_inr"] == 100.0

    with Session() as db:
        events_before = db.scalar(select(func.count(Event.id)).where(Event.user_id == DEMO_USER_ID))

    proposal = RippleExtractionProposal(
        constraints=[
            ConstraintProposal(type="time_min", value=30, scope="today"),
            ConstraintProposal(type="budget_inr", value=70.0, scope="today", applies_to="dinner"),
        ],
        readiness=ReadinessProposal(
            sleep_hours=5.0,
            soreness=[SorenessItem(region="legs", level=4)],
        ),
    )

    # First interpretation: leave unconfirmed -> DB unchanged -> reject -> 0 events written
    with patch("app.api.routes.voice.extract_proposal", new_callable=AsyncMock) as mock_ext:
        mock_ext.return_value = {"ok": True, "proposal": proposal, "latency_ms": 18.0, "attempts": 1}
        interp_rej_res = client.post(
            "/api/interpret",
            json={"text": "Only 30 min, slept 5 hours, legs sore, 70 rupees dinner"},
        )
    assert interp_rej_res.status_code == 200
    rej_id = interp_rej_res.json()["interpretation_id"]

    # Unconfirmed leaves plan and event count unchanged
    pre_plan = client.get("/api/plan/today").json()["plan"]
    assert pre_plan["constraints"]["time_min"] == 60
    assert pre_plan["dinner"]["budget_inr"] == 100.0
    with Session() as db:
        assert (
            db.scalar(select(func.count(Event.id)).where(Event.user_id == DEMO_USER_ID))
            == events_before
        )

    # Reject transitions interpretation to rejected and writes 0 events
    rej_res = client.post(f"/api/interpret/{rej_id}/reject")
    assert rej_res.status_code == 200
    assert rej_res.json() == {"status": "rejected", "interpretation_id": rej_id}
    with Session() as db:
        row = db.get(Interpretation, rej_id)
        assert row is not None and row.status == "rejected"
        assert (
            db.scalar(select(func.count(Event.id)).where(Event.user_id == DEMO_USER_ID))
            == events_before
        )

    # Re-rejecting or confirming a rejected interpretation returns 409; missing returns 404
    assert client.post(f"/api/interpret/{rej_id}/reject").status_code == 409
    assert (
        client.post(
            f"/api/interpret/{rej_id}/confirm",
            json={"edited_proposal": interp_rej_res.json()["proposal"]},
        ).status_code
        == 409
    )
    assert client.post("/api/interpret/int_does_not_exist/reject").status_code == 404

    # Second interpretation: confirm persists exactly once
    with patch("app.api.routes.voice.extract_proposal", new_callable=AsyncMock) as mock_ext:
        mock_ext.return_value = {"ok": True, "proposal": proposal, "latency_ms": 15.0, "attempts": 1}
        interp_ok_res = client.post(
            "/api/interpret",
            json={"text": "Only 30 min, slept 5 hours, legs sore, 70 rupees dinner"},
        )
    assert interp_ok_res.status_code == 200
    ok_id = interp_ok_res.json()["interpretation_id"]

    confirm_res = client.post(
        f"/api/interpret/{ok_id}/confirm",
        json={"edited_proposal": interp_ok_res.json()["proposal"]},
    )
    assert confirm_res.status_code == 200
    bundle = confirm_res.json()["plan_bundle"]
    new_plan = bundle["plan"]
    diff = bundle["diff"]

    assert new_plan["readiness"]["level"] == "amber"
    assert new_plan["workout"]["estimated_min"] <= base_dur
    assert new_plan["workout"]["estimated_min"] <= 30.0
    assert new_plan["dinner"]["budget_inr"] == 70.0
    assert new_plan["dinner"]["approx_price_inr"] <= 70.0
    assert diff["has_previous"] is True
    assert "unchanged_items" in diff
    assert isinstance(diff["unchanged_items"], list)
    for item in diff["unchanged_items"]:
        assert {"domain", "name", "reason"}.issubset(item.keys())

    # Double-confirm blocked (persisted exactly once)
    dup_confirm = client.post(
        f"/api/interpret/{ok_id}/confirm",
        json={"edited_proposal": interp_ok_res.json()["proposal"]},
    )
    assert dup_confirm.status_code == 409


def test_body_metrics_patch_persists_refreshed_plan(audit_ctx):
    client, Session = audit_ctx
    with Session() as db:
        before_count = db.scalar(select(func.count(Plan.id)).where(Plan.user_id == DEMO_USER_ID))

    res = client.patch(
        "/api/nutrition/body-metrics",
        json={"age": 22, "height_cm": 176, "weight_kg": 72, "goal": "maintenance"},
    )
    assert res.status_code == 200
    with Session() as db:
        after_count = db.scalar(select(func.count(Plan.id)).where(Plan.user_id == DEMO_USER_ID))
        assert after_count == before_count + 1
        prof = db.get(Profile, DEMO_USER_ID)
        assert prof is not None and prof.goal == "maintenance"


def test_ist_date_bucketing_used_for_default_meal_and_day_routes(audit_ctx):
    client, _ = audit_ctx
    ist_today = to_local_date(datetime(2026, 12, 26, 20, 30, tzinfo=timezone.utc)).isoformat()
    assert ist_today == "2026-12-27"

    with patch("app.api.routes.nutrition.to_local_date") as mock_local:
        from datetime import date

        mock_local.return_value = date(2026, 12, 27)
        food_res = client.get("/api/foods/search?q=idli")
        assert food_res.status_code == 200
        fid = food_res.json()["items"][0]["id"]

        meal_res = client.post(
            "/api/meals",
            json={"slot": "breakfast", "items": [{"food_id": fid, "qty": 2}]},
        )
        assert meal_res.status_code == 200
        assert meal_res.json()["nutrition_day"]["date"] == "2026-12-27"

        day_res = client.get("/api/nutrition/day")
        assert day_res.status_code == 200
        assert day_res.json()["date"] == "2026-12-27"


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("Tamil", "எனக்கு முழங்கால் வலி உள்ளது"),
        ("Hindi", "मेरे कंधे में दर्द है"),
        ("Telugu", "నా మోకాలిలో నొప్పి ఉంది"),
        ("Kannada", "ನನ್ನ ಭುಜದಲ್ಲಿ ನೋವು ಇದೆ"),
        ("Malayalam", "എന്റെ കാൽമുട്ടിൽ വേദന ഉണ്ട്"),
        ("Bengali", "আমার হাঁটুতে ব্যথা আছে"),
        ("Marathi_1", "माझ्या गुडघ्यात दुखणे आहे"),
        ("Marathi_2", "माझ्या खांद्यात वेदना आहेत"),
    ],
)
def test_prism_offline_pain_keywords_multilingual(lang, text):
    res = deterministic_triage_fallback(text)
    assert res["pain_risk"] is True, f"Expected pain_risk=True for {lang}: {text}"
    assert res["urgency"] == "high"
