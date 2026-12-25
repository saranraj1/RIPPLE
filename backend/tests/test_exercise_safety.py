from __future__ import annotations

import json

import pytest
from sqlalchemy.orm import sessionmaker

from app.db.models import Exercise
from app.db.seed import seed_exercises
from app.db.session import _make_engine, init_db
from app.exercise.planner import build_workout_session


@pytest.fixture()
def db_session(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'ex.db').as_posix()}")
    init_db(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with Session() as db:
        seed_exercises(db)
        yield db
    engine.dispose()


def test_exercise_seed_has_25_plus_and_home_swaps(db_session):
    all_ex = db_session.query(Exercise).all()
    assert len(all_ex) >= 25
    home_groups = {e.substitution_group for e in all_ex if e.home_suitable}
    for e in all_ex:
        if not e.home_suitable:
            assert e.substitution_group in home_groups, f"No home substitute for {e.id}"


def test_r8_pain_flag_excludes_shoulder_overhead(db_session):
    session = build_workout_session(
        db_session,
        goal="muscle_gain",
        experience_level="beginner",
        available_time_min=45,
        gym_ok=True,
        equipment=["gym_full", "dumbbells", "bodyweight"],
        readiness_level="amber",
        sore_regions=set(),
        pain_items=[{"region": "right shoulder"}],
    )
    excluded = set(session["excluded_by_pain"])
    assert "Barbell Overhead Press" in excluded
    assert "DB Overhead Press" in excluded
    names = {i["name"] for i in session["items"]}
    assert "Barbell Overhead Press" not in names
    assert "DB Overhead Press" not in names


def test_r3_gym_closed_and_r1_time_cap(db_session):
    session = build_workout_session(
        db_session,
        goal="muscle_gain",
        experience_level="beginner",
        available_time_min=25,
        gym_ok=False,
        equipment=["dumbbells", "bodyweight"],
        readiness_level="amber",
        sore_regions={"legs"},
        pain_items=[],
    )
    assert session["estimated_min"] <= 25.0
    assert session["superset_applied"] is True
    for item in session["items"]:
        ex = db_session.get(Exercise, item["id"])
        assert ex.home_suitable is True


def test_elbow_pain_excludes_tagged_and_low_time_is_not_clamped(db_session):
    session = build_workout_session(
        db_session,
        goal="muscle_gain",
        experience_level="beginner",
        available_time_min=45,
        gym_ok=True,
        equipment=["gym_full", "dumbbells", "bodyweight"],
        readiness_level="green",
        sore_regions=set(),
        pain_items=[{"region": "right elbow"}],
    )
    assert len(session["excluded_by_pain"]) > 0
    assert any(len(it.get("substitutes", [])) > 0 for it in session["items"])

    tiny = build_workout_session(
        db_session,
        goal="muscle_gain",
        experience_level="beginner",
        available_time_min=10,
        gym_ok=True,
        equipment=["gym_full", "dumbbells", "bodyweight"],
        readiness_level="green",
        sore_regions=set(),
        pain_items=[],
    )
    # Verify estimated_min matches actual computed duration (never dishonestly clamped)
    from app.exercise.planner import _total_minutes
    from app.db.models import Exercise as ExModel

    expected_min = _total_minutes(
        [{**it, "_ex": db_session.get(ExModel, it["id"])} for it in tiny["items"]],
        tiny["superset_applied"],
    )
    assert tiny["estimated_min"] == expected_min


def test_zero_equipment_and_r8_alternatives_exist(db_session):
    assert db_session.query(Exercise).count() == 46

    # Pure bodyweight (zero equipment, no gym)
    bw = build_workout_session(
        db_session,
        goal="muscle_gain",
        experience_level="beginner",
        available_time_min=45,
        gym_ok=False,
        equipment=["bodyweight"],
        readiness_level="green",
        sore_regions=set(),
        pain_items=[],
    )
    assert len(bw["items"]) >= 4
    for it in bw["items"]:
        ex = db_session.get(Exercise, it["id"])
        assert "bodyweight" in json.loads(ex.equipment_json)

    # Shoulder pain still has Landmine Angled Press (no dead-end)
    sh = build_workout_session(
        db_session,
        goal="muscle_gain",
        experience_level="beginner",
        available_time_min=60,
        gym_ok=True,
        equipment=["gym_full", "dumbbells", "bodyweight"],
        readiness_level="green",
        sore_regions=set(),
        pain_items=[{"region": "shoulder"}],
    )
    assert "landmine_press" in {i["id"] for i in sh["items"]}

    # Knee pain still has hinge/glute lower-body loading
    kn = build_workout_session(
        db_session,
        goal="muscle_gain",
        experience_level="beginner",
        available_time_min=60,
        gym_ok=True,
        equipment=["gym_full", "dumbbells", "bodyweight"],
        readiness_level="green",
        sore_regions=set(),
        pain_items=[{"region": "knee"}],
    )
    assert any(i["id"] in {"seated_hip_thrust", "glute_bridge", "single_leg_glute_bridge", "bb_rdl", "db_rdl"} for i in kn["items"])
