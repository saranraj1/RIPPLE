from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.context.snapshot import build_snapshot
from app.core.config import settings
from app.db.models import Profile, User
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods, utc_now_iso
from app.db.session import _make_engine, get_db, init_db
from app.interpret.schemas import (
    ConstraintProposal,
    PainItem,
    ReadinessProposal,
    RippleExtractionProposal,
    SorenessItem,
)
from app.main import app


@pytest.fixture()
def e2e_ctx(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'e2e_arun.db').as_posix()}")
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
        # Configure synthetic Arun baseline: 60 min workout, ₹115 dinner budget, gym open
        prof = db.get(Profile, DEMO_USER_ID)
        assert prof is not None
        prof.age = 20
        prof.goal = "muscle_gain"
        prof.diet_type = "eggetarian"
        prof.allergens_json = json.dumps(["nuts"])
        prof.standing_constraints_json = json.dumps(
            {
                "time_min": 60,
                "dinner_budget_inr": 115.0,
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


def test_e2e_arun_cross_domain_ripple_scenario(e2e_ctx, monkeypatch):
    """End-to-end synthetic Arun scenario: 60m/₹115 -> 5h sleep, legs sore, 30m, ₹70 dinner."""
    client, Session = e2e_ctx
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")

    # 1. Baseline plan
    base_res = client.get("/api/plan/today")
    assert base_res.status_code == 200
    base_plan = base_res.json()["plan"]
    base_dur = base_plan["workout"]["estimated_min"]
    base_dinner_budget = base_plan["dinner"]["budget_inr"]
    assert base_dinner_budget == 115.0

    # 2. Interpret Tanglish update (mocked LLM -> real Pydantic + pending Interpretation)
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
    with patch("app.api.routes.voice.extract_proposal", new_callable=AsyncMock) as mock_ext:
        mock_ext.return_value = {"ok": True, "proposal": proposal, "latency_ms": 25.0, "attempts": 1}
        interp_res = client.post(
            "/api/interpret",
            json={"text": "Slept 5 hours, legs sore, only 30 min today, 70 rupees dinner"},
        )
    assert interp_res.status_code == 200
    interp_body = interp_res.json()
    interp_id = interp_body["interpretation_id"]
    assert interp_body["status"] == "pending"

    # 3. Verify plan has NOT mutated before user confirmation
    pre_confirm = client.get("/api/plan/today").json()["plan"]
    assert pre_confirm["constraints"]["time_min"] == 60
    assert pre_confirm["dinner"]["budget_inr"] == 115.0

    # 4. User confirms -> events committed -> ContextSnapshot rebuilt -> Ripple Planner runs
    confirm_res = client.post(
        f"/api/interpret/{interp_id}/confirm",
        json={"edited_proposal": interp_body["proposal"]},
    )
    assert confirm_res.status_code == 200
    cb = confirm_res.json()
    bundle = cb["plan_bundle"]
    new_plan = bundle["plan"]
    diff = bundle["diff"]
    trace_ids = {t["rule_id"] for t in bundle["trace"]}

    # 5. Cross-domain adaptation verified
    assert new_plan["readiness"]["level"] == "amber"
    assert new_plan["workout"]["estimated_min"] <= base_dur
    assert new_plan["workout"]["estimated_min"] <= 30.0
    assert new_plan["dinner"]["budget_inr"] == 70.0
    assert new_plan["dinner"]["approx_price_inr"] <= 70.0
    assert new_plan["meals"]["daily_budget_inr"] == 180.0
    assert diff["has_previous"] is True
    assert {"R1", "R2", "R4"}.issubset(trace_ids)

    # 6. Preserved constraints remain intact
    preserved_low = " ".join(new_plan["preserved"]).lower()
    assert "eggetarian" in preserved_low
    assert "nuts" in preserved_low

    # 7. Determinism check: rebuilding snapshot yields identical hash
    with Session() as db:
        snap1 = build_snapshot(db, DEMO_USER_ID)
        snap2 = build_snapshot(db, DEMO_USER_ID)
        assert snap1.snapshot_hash == snap2.snapshot_hash


def test_e2e_pain_flag_overrides_normal_plan(e2e_ctx, monkeypatch):
    """Pain flag must force RED readiness and R8 safety rule even with good sleep/time."""
    client, _ = e2e_ctx
    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")

    proposal = RippleExtractionProposal(
        readiness=ReadinessProposal(pain=[PainItem(region="right shoulder")])
    )
    with patch("app.api.routes.voice.extract_proposal", new_callable=AsyncMock) as mock_ext:
        mock_ext.return_value = {"ok": True, "proposal": proposal, "latency_ms": 20.0, "attempts": 1}
        interp = client.post("/api/interpret", json={"text": "sharp right shoulder pain"}).json()

    cb = client.post(
        f"/api/interpret/{interp['interpretation_id']}/confirm",
        json={"edited_proposal": interp["proposal"]},
    ).json()
    new_plan = cb["plan_bundle"]["plan"]
    trace_ids = {t["rule_id"] for t in cb["plan_bundle"]["trace"]}

    assert new_plan["readiness"]["level"] == "red"
    assert "R8" in trace_ids
    assert len(new_plan["workout"]["excluded_by_pain"]) > 0
