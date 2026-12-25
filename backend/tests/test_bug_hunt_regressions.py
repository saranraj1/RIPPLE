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


@pytest.mark.asyncio
async def test_prism_non_dict_false_string_and_tanglish_vali(monkeypatch):
    from app.sarvam.prism import deterministic_triage_fallback

    monkeypatch.setattr(settings, "sarvam_api_key", "test-key")
    for raw_val in ("false", "no", "0"):
        fake_resp = type(
            "Resp",
            (),
            {"json": lambda self, v=raw_val: {"answers": {"pain_risk": v, "intent_domain": "nutrition", "urgency": "routine"}}},
        )()
        with patch("app.sarvam.prism.sarvam_request", new_callable=AsyncMock, return_value=fake_resp):
            res = await triage_input_with_prism("ate rice")
        assert res["pain_risk"] is False
        assert res["pain_probability"] == 0.0

    assert deterministic_triage_fallback("knee vali irukku")["pain_risk"] is True
    assert deterministic_triage_fallback("valid syntax")["pain_risk"] is False


@pytest.mark.asyncio
async def test_food_resolver_preserves_high_conf_fuzzy_dish_match(reg_ctx):
    from app.interpret.food_resolver import resolve_meal_items

    _, Session = reg_ctx
    with Session() as db:
        items = await resolve_meal_items(
            db, [{"name_as_said": "egg dosai", "qty": 2, "unit": None, "slot": "breakfast"}]
        )
    assert len(items) == 1
    assert items[0]["status"] in {"resolved", "ambiguous"}
    assert items[0]["qty"] == 2
    assert items[0]["candidates"][0]["food_id"] == "egg_dosa"


def test_stt_bigram_loop_allows_legitimate_logs():
    from app.sarvam.stt import _looks_like_hallucination_loop

    assert _looks_like_hallucination_loop("morning 2 idli afternoon 2 idli night 2 idli") is False
    assert _looks_like_hallucination_loop("bench 3 sets row 3 sets curl 3 sets") is False
    assert _looks_like_hallucination_loop("idli dosa idli dosa idli dosa") is True


def test_snapshot_malformed_readiness_and_blank_safety_flag(reg_ctx):
    _, Session = reg_ctx
    with Session() as db:
        append_event(
            db,
            user_id=DEMO_USER_ID,
            event_type="readiness_reported",
            payload={"sleep_hours": "bad", "fatigue": float("inf"), "soreness": ["oops"], "pain": [123]},
            provenance="user_explicit",
        )
        append_event(
            db,
            user_id=DEMO_USER_ID,
            event_type="safety_flag_raised",
            payload={"region": "   ", "note": "hurts"},
            provenance="user_explicit",
        )
        db.commit()
        snap = build_snapshot(db, DEMO_USER_ID)
        assert snap.readiness.sleep_hours is None
        assert snap.readiness.fatigue is None
        assert any(p.get("region") == "joint" for p in snap.readiness.pain)


def test_ist_date_bucketing_after_midnight(reg_ctx):
    from app.nutrition.calculator import calculate_day_nutrition

    _, Session = reg_ctx
    with Session() as db:
        append_event(
            db,
            user_id=DEMO_USER_ID,
            event_type="meal_logged",
            payload={"items": [{"food_id": "idli", "qty": 2, "unit": "piece", "status": "resolved", "slot": "breakfast"}]},
            provenance="user_explicit",
            occurred_at="2026-12-25T01:00:00+05:30",
        )
        db.commit()
        nut = calculate_day_nutrition(db, DEMO_USER_ID, "2026-12-25")
        assert nut["logged_item_count"] >= 1


def test_assessment_ignores_low_coverage_day_dragging_average(reg_ctx):
    from datetime import date, timedelta

    from app.db.models import DayStatus
    from app.nutrition.assessment import assess_nutrition_window

    _, Session = reg_ctx
    end = date(2026, 12, 25)
    with Session() as db:
        f_full = Food(
            id="test_full_cov_food",
            name="Test Full Coverage Food",
            category="staple",
            diet_tags_json=json.dumps(["veg"]),
            serving_unit="serving",
            grams_per_unit=100.0,
            approx_price_inr=20.0,
            source_name="test",
            source_version="test",
        )
        f_null_p = Food(
            id="test_missing_prot_food",
            name="Test Missing Protein Food",
            category="staple",
            diet_tags_json=json.dumps(["veg"]),
            serving_unit="serving",
            grams_per_unit=500.0,
            approx_price_inr=20.0,
            source_name="test",
            source_version="test",
        )
        db.add_all([f_full, f_null_p])
        db.flush()
        db.add(
            FoodNutrient(
                food_id=f_full.id,
                nutrient_code="protein_g",
                per_100g=1.0,
                source_name="test",
                source_version="test",
            )
        )
        db.add(
            FoodNutrient(
                food_id=f_null_p.id,
                nutrient_code="protein_g",
                per_100g=None,
                source_name="test",
                source_version="test",
            )
        )
        # 3 complete 100%-coverage days + 1 complete low-coverage day should NOT hit 4 valid days
        for i in range(4):
            d = end - timedelta(days=i)
            db.add(DayStatus(user_id=DEMO_USER_ID, date=d.isoformat(), is_complete=True))
            items = [{"food_id": f_full.id, "qty": 1, "unit": "serving", "status": "resolved", "slot": "lunch"}]
            if i == 0:
                items.append(
                    {"food_id": f_null_p.id, "qty": 1, "unit": "serving", "status": "resolved", "slot": "dinner"}
                )
            append_event(
                db,
                user_id=DEMO_USER_ID,
                event_type="meal_logged",
                payload={"items": items},
                provenance="user_explicit",
                occurred_at=f"{d.isoformat()}T13:00:00+05:30",
            )
        db.commit()
        res = assess_nutrition_window(db, DEMO_USER_ID, end_date=end, days=7)
        assert res["complete_days"] == 4
        assert res["patterns"]["protein_g"]["days_with_data"] == 3
        assert res["patterns"]["protein_g"]["status"] == "insufficient_data"
        for info in res["patterns"].values():
            assert info["status"] != "consistently_low"


def test_recommendations_inf_budget_and_strict_null_macros(reg_ctx):
    from sqlalchemy import select

    from app.nutrition.recommendations import suggest_day_meals

    _, Session = reg_ctx
    with Session() as db:
        res = suggest_day_meals(db, dinner_budget_inr=float("inf"))
        assert math.isfinite(res["daily_budget_inr"])

        existing_ids = {f.id for f in db.scalars(select(Food)).all()}
        f_null = Food(
            id="test_null_macro_food",
            name="Test Null Macro",
            category="legume",
            diet_tags_json=json.dumps(["veg", "eggetarian", "non_veg"]),
            serving_unit="piece",
            grams_per_unit=100.0,
            approx_price_inr=10.0,
            source_name="test",
            source_version="test",
        )
        db.add(f_null)
        db.flush()
        db.add(
            FoodNutrient(
                food_id=f_null.id,
                nutrient_code="protein_g",
                per_100g=None,
                source_name="test",
                source_version="test",
            )
        )
        db.commit()
        combo = suggest_budget_meals(
            db,
            budget_inr=50.0,
            diet_type="eggetarian",
            meal_slot="dinner",
            exclude_ids=existing_ids,
        )
        assert any(item["food_id"] == f_null.id for item in combo["items"])
        assert combo["incomplete_macros"] is True
        assert combo["macros"]["protein_g"] is None
        assert combo["macros"]["kcal"] is None


def test_malformed_later_readiness_preserves_prior_red(reg_ctx):
    _, Session = reg_ctx
    with Session() as db:
        append_event(
            db,
            user_id=DEMO_USER_ID,
            event_type="readiness_reported",
            payload={
                "sleep_hours": 4.0,
                "fatigue": 5,
                "soreness": [{"region": "legs", "level": 4}],
                "pain": [{"region": "knee"}],
            },
            provenance="user_explicit",
            occurred_at="2026-12-25T08:00:00+05:30",
        )
        append_event(
            db,
            user_id=DEMO_USER_ID,
            event_type="readiness_reported",
            payload={
                "sleep_hours": "bad",
                "fatigue": float("inf"),
                "soreness": "invalid",
                "pain": "invalid",
            },
            provenance="user_explicit",
            occurred_at="2026-12-25T09:00:00+05:30",
        )
        db.commit()
        snap = build_snapshot(db, DEMO_USER_ID)
        assert snap.readiness.sleep_hours == 4.0
        assert snap.readiness.fatigue == 5
        assert snap.readiness.soreness == [{"region": "legs", "level": 4}]
        assert snap.readiness.pain == [{"region": "knee"}]
        assert assess_readiness(snap)["level"] == "red"


def test_production_requires_session_secret(monkeypatch):
    from app.core.config import _parse_session_secret

    monkeypatch.setenv("RIPPLE_ENV", "production")
    monkeypatch.delenv("RIPPLE_SESSION_SECRET", raising=False)
    with pytest.raises(ValueError, match="RIPPLE_SESSION_SECRET"):
        _parse_session_secret()


def test_delete_me_clears_session_cookie(reg_ctx):
    client, _ = reg_ctx
    reg = client.post(
        "/api/auth/register",
        json={"username": "del_cookie_user", "password": "strong_password", "label": "Del User"},
    )
    assert reg.status_code == 200
    tok = reg.json()["session_token"]
    del_res = client.delete("/api/me", headers={"Authorization": f"Bearer {tok}"})
    assert del_res.status_code == 200
    set_cookie = del_res.headers.get("set-cookie", "")
    assert "ripple_session=" in set_cookie


@pytest.mark.asyncio
async def test_checkin_done_empty_text_stays_done():
    from app.sarvam.checkin_agent import run_checkin_turn

    res = await run_checkin_turn("done", "")
    assert res["done"] is True


@pytest.mark.asyncio
async def test_tts_pace_rounding_and_speaker_validation(reg_ctx):
    from app.sarvam.client import SarvamRequestError
    from app.sarvam.tts import make_tts_cache_key, synthesize_speech_cached

    assert make_tts_cache_key("hi", pace=1.001) == make_tts_cache_key("hi", pace=1.004)
    _, Session = reg_ctx
    with Session() as db:
        with pytest.raises(SarvamRequestError):
            await synthesize_speech_cached(db, "hello", speaker="unknown_speaker")


@pytest.mark.asyncio
async def test_doc_ai_filename_sanitization():
    from app.sarvam.doc_ai import parse_document_with_sarvam

    captured = {}

    async def _fake_req(method, url, **kwargs):
        if kwargs.get("files"):
            captured["files"] = kwargs["files"]
        return type("Resp", (), {"json": lambda self: {"job_id": "j1", "status": "completed", "markdown": "ok"}})()

    with patch("app.sarvam.doc_ai.sarvam_request", side_effect=_fake_req):
        await parse_document_with_sarvam(b"fake", filename='../../bad\r\n"name".pdf', content_type="application/pdf")
    sent_name = captured["files"][0][1][0]
    assert ".." not in sent_name
    assert "/" not in sent_name
    assert "\\" not in sent_name
    assert "\r" not in sent_name
    assert "\n" not in sent_name
    assert '"' not in sent_name


@pytest.mark.asyncio
async def test_tts_cloned_voice_uses_clone_endpoint_and_falls_back(reg_ctx, monkeypatch):
    import base64

    from app.sarvam.client import SarvamUnavailableError
    from app.sarvam.tts import make_tts_cache_key, synthesize_speech_cached

    fake_wav_b64 = base64.b64encode(b"RIFF\x24\x00\x00\x00WAVEfmt ").decode("ascii")
    assert make_tts_cache_key("hi", voice_id="svc-123") != make_tts_cache_key("hi")

    calls = []

    async def _ok_clone(method, url, **kwargs):
        calls.append((url, kwargs.get("json_body")))
        return type("Resp", (), {"json": lambda self: {"audios": [fake_wav_b64]}})()

    monkeypatch.setattr(settings, "sarvam_cloned_voice_id", "svc-test-voice")
    _, Session = reg_ctx
    with Session() as db:
        with patch("app.sarvam.tts.sarvam_request", side_effect=_ok_clone):
            res = await synthesize_speech_cached(db, "Vanakkam RIPPLE", language_code="ta-IN")
            assert res["voice_source"] == "cloned"
            assert res["cached"] is False
            assert calls[0][0].endswith("/voices/clone")
            assert calls[0][1]["voice_id"] == "svc-test-voice"
            # Cache hit avoids second upstream call
            res_hit = await synthesize_speech_cached(db, "Vanakkam RIPPLE", language_code="ta-IN")
            assert res_hit["cached"] is True
            assert res_hit["voice_source"] == "cloned"
            assert len(calls) == 1

    # Fallback to bulbul:v3 when /voices/clone fails
    fb_calls = []

    async def _fail_clone_then_ok_tts(method, url, **kwargs):
        fb_calls.append(url)
        if url.endswith("/voices/clone"):
            raise SarvamUnavailableError("clone down")
        return type("Resp", (), {"json": lambda self: {"audios": [fake_wav_b64]}})()

    with Session() as db:
        with patch("app.sarvam.tts.sarvam_request", side_effect=_fail_clone_then_ok_tts):
            fb = await synthesize_speech_cached(db, "Fallback check", language_code="ta-IN")
            assert fb["cached"] is False
            assert "voice_source" not in fb
            assert any(u.endswith("/voices/clone") for u in fb_calls)
            assert any(u.endswith("/text-to-speech") for u in fb_calls)

    # Text > 1000 chars skips /voices/clone and goes straight to /text-to-speech
    long_calls = []

    async def _track_long(method, url, **kwargs):
        long_calls.append(url)
        return type("Resp", (), {"json": lambda self: {"audios": [fake_wav_b64]}})()

    with Session() as db:
        with patch("app.sarvam.tts.sarvam_request", side_effect=_track_long):
            await synthesize_speech_cached(db, "a" * 1050, language_code="ta-IN")
            assert len(long_calls) == 1
            assert long_calls[0].endswith("/text-to-speech")
