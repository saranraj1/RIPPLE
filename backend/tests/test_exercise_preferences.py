from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.context.events import append_event
from app.context.snapshot import build_snapshot
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods
from app.db.session import _make_engine, get_db, init_db
from app.main import app
from app.planner.ripple import plan_day


@pytest.fixture()
def pref_ctx(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'pref.db').as_posix()}")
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


def test_cold_start_empty_preferences_allows_all_no_r11(pref_ctx):
    _, Session = pref_ctx
    with Session() as db:
        snap = build_snapshot(db, DEMO_USER_ID)
        assert snap.preferred_exercises == []
        res = plan_day(db, snap)
        assert res["plan"]["workout"]["preferred_active"] is False
        assert res["plan"]["workout"]["override_items"] == []
        assert all(t["rule_id"] != "R11" for t in res["trace"])


def test_exercises_catalog_and_put_preferences_with_r11_override(pref_ctx):
    client, _ = pref_ctx
    cat = client.get("/api/exercises")
    assert cat.status_code == 200
    assert cat.json()["total"] == 46

    # Pick only incline_push_up (horizontal_push) -> other patterns must trigger R11 with reason
    put = client.put("/api/me/exercises", json={"preferred_exercises": ["incline_push_up", "bogus_id"]})
    assert put.status_code == 200
    data = put.json()
    assert data["preferred_exercises"] == ["incline_push_up"]

    workout = data["plan_bundle"]["plan"]["workout"]
    assert workout["preferred_active"] is True
    picked = {i["id"]: i for i in workout["items"]}
    assert "incline_push_up" in picked
    assert picked["incline_push_up"]["is_override"] is False

    # Any unselected exercise present must be flagged is_override=True with reason
    overrides = [i for i in workout["items"] if i["id"] != "incline_push_up"]
    assert len(overrides) > 0
    for ov in overrides:
        assert ov["is_override"] is True
        assert ov["override_reason"]

    fired = {t["rule_id"] for t in data["plan_bundle"]["trace"]}
    assert "R11" in fired

    # Clearing preferences removes R11
    cleared = client.put("/api/me/exercises", json={"preferred_exercises": []}).json()
    assert cleared["preferred_exercises"] == []
    assert all(t["rule_id"] != "R11" for t in cleared["plan_bundle"]["trace"])


def test_r11_explains_r8_pain_exclusion_of_preferred_exercise(pref_ctx):
    client, Session = pref_ctx
    client.put("/api/me/exercises", json={"preferred_exercises": ["bb_ohp", "incline_push_up"]})
    with Session() as db:
        append_event(
            db,
            user_id=DEMO_USER_ID,
            event_type="safety_flag_raised",
            payload={"region": "shoulder"},
            provenance="user_stated",
        )
        db.commit()
        snap = build_snapshot(db, DEMO_USER_ID)
        res = plan_day(db, snap)
        # Note: shoulder pain triggers RED readiness in assess_readiness; call build_workout_session directly at green
        from app.exercise.planner import build_workout_session

        ws = build_workout_session(
            db,
            goal="muscle_gain",
            experience_level="beginner",
            available_time_min=60,
            gym_ok=True,
            equipment=["gym_full", "dumbbells", "bodyweight"],
            readiness_level="green",
            sore_regions=set(),
            pain_items=[{"region": "shoulder"}],
            preferred_exercises={"bb_ohp", "incline_push_up"},
        )
        lp = next(i for i in ws["items"] if i["id"] == "landmine_press")
        assert lp["is_override"] is True
        assert "R8" in lp["override_reason"]
