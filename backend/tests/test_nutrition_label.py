from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select

from app.context.events import IST, to_local_date
from app.db.models import Event
from app.db.session import SessionLocal
from app.interpret.nutrition_label import (
    NutritionLabelFacts,
    NutritionLabelProposal,
    check_label_kcal_consistency,
    compute_macro_check,
    parse_nutrition_label_text,
)
from app.main import app
from app.nutrition.calculator import calculate_day_nutrition


def _register_consented(client: TestClient) -> tuple[str, dict[str, str]]:
    uname = f"lbl_{uuid.uuid4().hex[:8]}"
    r = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "TestPassword!123",
            "label": "Label Tester",
            "goal": "muscle_gain",
            "diet_type": "vegetarian",
            "allergens": [],
            "experience_level": "beginner",
            "preferred_language": "en-IN",
            "consent_sarvam": True,
        },
    )
    assert r.status_code == 200, r.text
    d = r.json()
    return d["user_id"], {
        "X-User-Id": d["user_id"],
        "Authorization": f"Bearer {d['session_token']}",
    }


def test_nutrition_label_facts_forbids_extra_and_nan():
    with pytest.raises(ValidationError):
        NutritionLabelFacts(kcal=100.0, unexpected_field=1)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        NutritionLabelFacts(kcal=float("nan"))
    with pytest.raises(ValidationError):
        NutritionLabelProposal(protein_g=-1.0)
    with pytest.raises(ValidationError):
        NutritionLabelProposal(kcal=float("inf"))
    with pytest.raises(ValidationError):
        NutritionLabelProposal(servings_eaten=0.0)


def test_parse_label_preserves_null_never_zero():
    text = """
    Oats Bar
    Nutrition Information (per 100 g)
    Serving size: 40 g
    Energy: 380 kcal
    Protein: 12 g
    Carbohydrates: 60 g
    Total Fat: 10 g
    """
    parsed = parse_nutrition_label_text(text)
    assert parsed is not None
    assert parsed["requires_confirmation"] is True
    facts = parsed["facts"]
    assert facts["product_name"] == "Oats Bar"
    assert facts["basis"] == "per_100g"
    assert facts["serving_size_g"] == 40.0
    assert facts["kcal"] == 380.0
    assert facts["protein_g"] == 12.0
    assert facts["carbs_g"] == 60.0
    assert facts["fat_g"] == 10.0
    assert facts["fiber_g"] is None
    assert facts["sugar_g"] is None
    assert facts["sodium_mg"] is None
    assert parsed["sanity_check"]["estimated_kcal"] == 378.0
    assert parsed["sanity_check"]["has_warning"] is False


def test_kcal_sanity_check_flags_high_divergence():
    facts = NutritionLabelFacts(kcal=500.0, protein_g=10.0, carbs_g=20.0, fat_g=5.0)
    sanity = check_label_kcal_consistency(facts)
    assert sanity.has_warning is True
    assert sanity.estimated_kcal == 165.0
    assert sanity.divergence_pct is not None and sanity.divergence_pct > 20.0
    assert sanity.warning_message is not None

    mc = compute_macro_check(facts)
    assert mc["warning"] is True
    assert mc["expected_kcal"] == 165.0
    assert mc["printed_kcal"] == 500.0
    assert mc["pct_diff"] is not None and abs(mc["pct_diff"]) > 20.0


def test_non_label_text_returns_none():
    assert parse_nutrition_label_text("Today mess menu: Idli, Sambar, Dosa") is None


def test_document_parse_and_confirm_per_100g_and_per_serving(monkeypatch):
    with TestClient(app) as client:
        user_id, headers = _register_consented(client)
        try:
            mock_doc = AsyncMock(
                return_value={
                    "job_id": "job_test_1",
                    "text": "Whey Protein\nNutrition Facts per 100g\nServing size: 30g\nEnergy: 400 kcal\nProtein: 75g\nCarbs: 10g\nFat: 6g",
                }
            )
            mock_llm = AsyncMock(
                return_value={
                    "content": json.dumps(
                        {
                            "kind": "nutrition_label",
                            "product_name": "Whey Protein",
                            "serving_size_g": 30.0,
                            "basis": "per_100g",
                            "kcal": 400.0,
                            "protein_g": 75.0,
                            "carbs_g": 10.0,
                            "fat_g": 6.0,
                            "fiber_g": None,
                            "sugar_g": None,
                            "sodium_mg": None,
                            "servings_eaten": 1.0,
                            "price_inr": None,
                        }
                    ),
                    "latency_ms": 215,
                }
            )
            monkeypatch.setattr("app.api.routes.voice.parse_document_with_sarvam", mock_doc)
            monkeypatch.setattr("app.interpret.nutrition_label.chat_json", mock_llm)

            # 1. Scan label -> stages pending Interpretation, ZERO Event rows created
            r_scan = client.post(
                "/api/document/parse",
                headers=headers,
                files={"file": ("label.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
                data={"language_code": "en-IN"},
            )
            assert r_scan.status_code == 200, r_scan.text
            scan_data = r_scan.json()
            assert scan_data["status"] == "pending"
            assert scan_data["kind"] == "nutrition_label"
            nl = scan_data["nutrition_label"]
            assert nl["proposal"]["protein_g"] == 75.0
            assert nl["proposal"]["fiber_g"] is None
            assert nl["macro_check"]["warning"] is False  # 4*75 + 4*10 + 9*6 = 394 vs 400

            with SessionLocal() as db:
                before_cnt = int(
                    db.scalar(select(func.count(Event.id)).where(Event.user_id == user_id)) or 0
                )
            assert before_cnt == 0

            # 2. Confirm per_100g (serving_size_g=30, servings_eaten=2 -> 60g -> 45g protein)
            confirm_label = dict(nl["proposal"])
            confirm_label["servings_eaten"] = 2.0
            confirm_label["price_inr"] = 55.0
            r_conf = client.post(
                f"/api/interpret/{scan_data['interpretation_id']}/confirm",
                headers=headers,
                json={"edited_proposal": scan_data["proposal"], "nutrition_label": confirm_label},
            )
            assert r_conf.status_code == 200, r_conf.text

            today = to_local_date(datetime.now(IST)).isoformat()
            with SessionLocal() as db:
                day1 = calculate_day_nutrition(db, user_id, today)
            assert day1["logged_item_count"] == 1
            assert day1["total_mass_g"] == 60.0
            assert day1["approx_cost_inr"] == 110.0
            assert day1["nutrients"]["protein_g"]["lower_bound"] == 45.0
            assert day1["nutrients"]["carbs_g"]["lower_bound"] == 6.0
            assert day1["nutrients"]["fat_g"]["lower_bound"] == 3.6
            assert day1["nutrients"]["fibre_g"]["lower_bound"] is None  # NULL != 0!
            assert day1["nutrients"]["iron_mg"]["lower_bound"] is None  # unlisted micro stays NULL

            # 3. Confirm a second scanned item with basis="per_serving"
            r_scan2 = client.post(
                "/api/document/parse",
                headers=headers,
                files={"file": ("bar.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
                data={"language_code": "en-IN"},
            )
            assert r_scan2.status_code == 200
            scan2 = r_scan2.json()
            per_serving_label = {
                "kind": "nutrition_label",
                "product_name": "Protein Bar",
                "serving_size_g": 40.0,
                "basis": "per_serving",
                "kcal": 200.0,
                "protein_g": 15.0,
                "carbs_g": 20.0,
                "fat_g": 6.0,
                "fiber_g": 5.0,
                "sugar_g": None,
                "sodium_mg": None,
                "servings_eaten": 1.0,
                "price_inr": 40.0,
            }
            r_conf2 = client.post(
                f"/api/interpret/{scan2['interpretation_id']}/confirm",
                headers=headers,
                json={"edited_proposal": scan2["proposal"], "nutrition_label": per_serving_label},
            )
            assert r_conf2.status_code == 200, r_conf2.text

            with SessionLocal() as db:
                day2 = calculate_day_nutrition(db, user_id, today)
            assert day2["logged_item_count"] == 2
            assert day2["total_mass_g"] == 100.0
            assert day2["approx_cost_inr"] == 150.0
            assert day2["nutrients"]["protein_g"]["lower_bound"] == 60.0  # 45 + 15
            assert day2["nutrients"]["fibre_g"]["lower_bound"] == 5.0
            assert day2["nutrients"]["fibre_g"]["coverage_pct"] == 40.0  # only the 40g bar reported fibre
        finally:
            client.delete("/api/me", headers=headers)
