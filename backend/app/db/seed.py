from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.context.events import append_event, to_local_date
from app.core.config import settings
from app.db.models import (
    DayStatus,
    Event,
    Exercise,
    Food,
    FoodAlias,
    FoodNutrient,
    Interpretation,
    Plan,
    Profile,
    RecommendationFeedback,
    User,
    UserFoodPriceOverride,
)
from app.db.session import SessionLocal, init_db
from app.interpret.food_resolver import normalize_food_text

DEMO_USER_ID = "demo-arun"
DATA_DIR = Path(__file__).resolve().parents[1] / "data"

ARUN_STANDING_CONSTRAINTS = {
    "time_min": 60,
    "gym_ok": True,
    "equipment": ["gym_full", "dumbbells", "bodyweight"],
    "dinner_budget_inr": 120,
}

# Realistic synthetic 7-day Arun meals (5 complete days, 2 incomplete days)
_SYNTHETIC_DAYS: list[tuple[int, bool, list[tuple[str, str, float, str]]]] = [
    (6, True, [("breakfast", "idli", 3, "piece"), ("breakfast", "sambar", 1, "bowl"), ("lunch", "cooked_rice", 2, "cup"), ("lunch", "dal", 1, "bowl"), ("lunch", "curd", 1, "bowl"), ("dinner", "chapati", 3, "piece"), ("dinner", "egg_boiled", 2, "egg")]),
    (5, True, [("breakfast", "dosa", 2, "piece"), ("breakfast", "chutney_coconut", 1, "bowl"), ("lunch", "cooked_rice", 2, "cup"), ("lunch", "sambar", 1, "bowl"), ("lunch", "keerai_kootu", 1, "bowl"), ("dinner", "egg_podimas", 2, "serving"), ("dinner", "chapati", 2, "piece"), ("snack", "milk", 1, "glass")]),
    (4, True, [("breakfast", "pongal", 1, "bowl"), ("lunch", "curd_rice", 1, "plate"), ("lunch", "egg_boiled", 2, "egg"), ("dinner", "idli", 3, "piece"), ("dinner", "sambar", 1, "bowl"), ("snack", "banana", 2, "piece"), ("snack", "roasted_chana", 1, "handful")]),
    (3, True, [("breakfast", "upma", 1, "bowl"), ("breakfast", "egg_boiled", 2, "egg"), ("lunch", "cooked_rice", 2, "cup"), ("lunch", "dal", 1, "bowl"), ("lunch", "curd", 1, "bowl"), ("dinner", "chapati", 3, "piece"), ("dinner", "paneer_bhurji", 1, "serving")]),
    (2, True, [("breakfast", "idli", 4, "piece"), ("breakfast", "sambar", 1, "bowl"), ("lunch", "rajma_chawal", 1, "plate"), ("dinner", "egg_dosa", 2, "piece"), ("snack", "milk", 1, "glass")]),
    (1, False, [("breakfast", "dosa", 2, "piece"), ("snack", "tea_milk", 1, "cup")]),  # incomplete day
    (0, False, [("breakfast", "idli", 3, "piece"), ("breakfast", "sambar", 1, "bowl")]),  # today (in progress)
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def seed_foods(db: Session) -> int:
    seed_path = DATA_DIR / "foods_seed.json"
    if not seed_path.exists():
        return 0
    raw_foods: list[dict[str, Any]] = json.loads(seed_path.read_text(encoding="utf-8"))
    count = 0
    for item in raw_foods:
        fid = item["id"]
        existing = db.get(Food, fid)
        if existing is None:
            try:
                with db.begin_nested():
                    db.add(
                        Food(
                            id=fid,
                            name=item["name"],
                            category=item["category"],
                            diet_tags_json=json.dumps(item.get("diet_tags", [])),
                            serving_unit=item["serving_unit"],
                            grams_per_unit=float(item["grams_per_unit"]),
                            approx_price_inr=float(item["approx_price_inr"]),
                            price_source="manual_estimate",
                            source_name=item.get("source_name", "IFCT_2017_USDA_cooked_est"),
                            source_version=item.get("source_version", "2026.12-mvp"),
                        )
                    )
                    db.flush()
                count += 1
            except IntegrityError:
                pass

        # Ensure aliases exist idempotently
        existing_aliases = {
            row.alias_normalized for row in db.query(FoodAlias).filter(FoodAlias.food_id == fid).all()
        }
        all_aliases = list(item.get("aliases", [])) + [item["name"]]
        for al in all_aliases:
            norm = normalize_food_text(al)
            if norm and norm not in existing_aliases:
                script = "taml" if any("\u0B80" <= ch <= "\u0BFF" for ch in al) else "latn"
                try:
                    with db.begin_nested():
                        db.add(FoodAlias(food_id=fid, alias_normalized=norm, script=script, source="seed"))
                        db.flush()
                    existing_aliases.add(norm)
                except IntegrityError:
                    pass

        # Ensure nutrient rows exist (preserving explicit NULLs!)
        for code, val in item.get("nutrients", {}).items():
            if db.get(FoodNutrient, (fid, code)) is None:
                try:
                    with db.begin_nested():
                        db.add(
                            FoodNutrient(
                                food_id=fid,
                                nutrient_code=code,
                                per_100g=None if val is None else float(val),
                                source_name=item.get("source_name", "IFCT_2017_USDA_cooked_est"),
                                source_version=item.get("source_version", "2026.12-mvp"),
                            )
                        )
                        db.flush()
                except IntegrityError:
                    pass
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return count


def seed_exercises(db: Session) -> int:
    seed_path = DATA_DIR / "exercises_seed.json"
    if not seed_path.exists():
        return 0
    raw_ex: list[dict[str, Any]] = json.loads(seed_path.read_text(encoding="utf-8"))
    count = 0
    for ex in raw_ex:
        if db.get(Exercise, ex["id"]) is None:
            try:
                with db.begin_nested():
                    db.add(
                        Exercise(
                            id=ex["id"],
                            name=ex["name"],
                            primary_muscles_json=json.dumps(ex["primary_muscles"]),
                            secondary_muscles_json=json.dumps(ex.get("secondary_muscles", [])),
                            direct_ratio=float(ex.get("direct_ratio", 0.5)),
                            movement_pattern=ex["movement_pattern"],
                            equipment_json=json.dumps(ex.get("equipment", [])),
                            is_compound=bool(ex.get("is_compound", True)),
                            difficulty=ex.get("difficulty", "beginner"),
                            risk_tags_json=json.dumps(ex.get("risk_tags", [])),
                            home_suitable=bool(ex.get("home_suitable", False)),
                            substitution_group=ex["substitution_group"],
                            setup_min=float(ex.get("setup_min", 1.0)),
                            work_min_per_set=float(ex.get("work_min_per_set", 0.75)),
                            rest_sec=int(ex.get("rest_sec", 90)),
                            cues=ex.get("cues", ""),
                        )
                    )
                    db.flush()
                count += 1
            except IntegrityError:
                pass
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return count


def seed_synthetic_arun_history(db: Session, user_id: str = DEMO_USER_ID) -> None:
    """Seed 7-day synthetic meal history (5 complete, 2 incomplete) and 3 demo workouts once per user."""
    today = to_local_date(datetime.now(timezone.utc))

    # Seed clearly labeled synthetic workout_logged rows idempotently per exercise_id
    # (covers both gym staples and R3 home-swapped exercises so Arun's Train tab shows cues)
    existing_wk_ids = {
        json.loads(ev.payload_json).get("exercise_id")
        for ev in db.query(Event)
        .filter(
            Event.user_id == user_id,
            Event.event_type == "workout_logged",
            Event.provenance == "synthetic_demo",
        )
        .all()
    }
    demo_workouts: list[tuple[int, str, int, int, float | None]] = [
        (2, "bb_bench", 1, 8, 40.0),
        (2, "goblet_squat", 1, 10, 12.0),
        (3, "db_row", 1, 10, 10.0),
        (2, "incline_push_up", 1, 12, None),
        (3, "inverted_row", 1, 10, None),
        (2, "bw_squat", 1, 15, None),
        (3, "glute_bridge", 1, 12, None),
        (4, "pike_push_up", 1, 8, None),
        (4, "farmer_carry", 1, 1, 12.0),
    ]
    added_wk = False
    for day_offset, ex_id, set_num, reps, weight_kg in demo_workouts:
        if ex_id in existing_wk_ids or db.get(Exercise, ex_id) is None:
            continue
        d_str = (today - timedelta(days=day_offset)).isoformat()
        append_event(
            db,
            user_id=user_id,
            event_type="workout_logged",
            payload={
                "exercise_id": ex_id,
                "set_num": set_num,
                "reps": reps,
                "weight_kg": weight_kg,
                "completed": True,
                "synthetic_seed": True,
            },
            provenance="synthetic_demo",
            occurred_at=f"{d_str}T14:00:00+00:00",
        )
        added_wk = True
    if added_wk:
        db.commit()

    existing_ds = db.query(DayStatus).filter(DayStatus.user_id == user_id).count()
    if existing_ds > 0:
        return

    for offset, is_complete, meals in _SYNTHETIC_DAYS:
        d = today - timedelta(days=offset)
        d_str = d.isoformat()
        db.add(DayStatus(user_id=user_id, date=d_str, is_complete=is_complete, marked_by="seed"))

        by_slot: dict[str, list[dict[str, Any]]] = {}
        for slot, fid, qty, unit in meals:
            food = db.get(Food, fid)
            if food is None:
                continue
            by_slot.setdefault(slot, []).append(
                {
                    "name_as_said": food.name.lower(),
                    "food_id": fid,
                    "food_name": food.name,
                    "qty": qty,
                    "unit": unit,
                    "slot": slot,
                    "status": "resolved",
                }
            )
        for slot, items in by_slot.items():
            append_event(
                db,
                user_id=user_id,
                event_type="meal_logged",
                payload={"slot": slot, "items": items, "synthetic_seed": True},
                provenance="synthetic_demo",
                occurred_at=f"{d_str}T09:00:00+00:00",
            )
    db.commit()


def ensure_demo_user(db: Session, *, with_history: bool = False) -> tuple[User, Profile]:
    user = db.get(User, DEMO_USER_ID)
    if user is None:
        user = User(
            id=DEMO_USER_ID,
            label="Arun",
            is_synthetic=False,
            created_at=utc_now_iso(),
        )
        db.add(user)
        db.flush()
    elif user.username is None and (
        not (user.label or "").strip()
        or user.label.strip().lower() in {"hacker", "ripple user (fresh start)"}
    ):
        # Keep the shared demo user's greeting honest as "Arun" without affecting registered accounts
        user.label = "Arun"
        db.flush()

    profile = db.get(Profile, DEMO_USER_ID)
    if profile is None:
        profile = Profile(
            user_id=DEMO_USER_ID,
            age=20,
            height_cm=174.0,
            weight_kg=67.0,
            goal="muscle_gain",
            diet_type="eggetarian",
            allergens_json=json.dumps(["nuts"]),
            experience_level="beginner",
            standing_constraints_json=json.dumps(ARUN_STANDING_CONSTRAINTS),
            consent_sarvam_at=None,
        )
        db.add(profile)
        db.flush()

    db.commit()
    seed_foods(db)
    seed_exercises(db)
    if with_history:
        seed_synthetic_arun_history(db, user.id)
    db.refresh(user)
    db.refresh(profile)
    return user, profile


def reset_demo_history(db: Session) -> None:
    if settings.is_production:
        raise RuntimeError("reset_demo_history cannot be run in production.")
    db.execute(delete(RecommendationFeedback).where(RecommendationFeedback.user_id == DEMO_USER_ID))
    db.execute(delete(Plan).where(Plan.user_id == DEMO_USER_ID))
    db.execute(delete(Interpretation).where(Interpretation.user_id == DEMO_USER_ID))
    db.execute(delete(UserFoodPriceOverride).where(UserFoodPriceOverride.user_id == DEMO_USER_ID))
    db.execute(delete(Event).where(Event.user_id == DEMO_USER_ID))
    db.execute(delete(DayStatus).where(DayStatus.user_id == DEMO_USER_ID))
    db.commit()
    seed_synthetic_arun_history(db, DEMO_USER_ID)


def main() -> None:
    init_db()
    with SessionLocal() as db:
        added_foods = seed_foods(db)
        added_ex = seed_exercises(db)
        user, profile = ensure_demo_user(db)
        total_foods = db.query(Food).count()
        total_ex = db.query(Exercise).count()
        print(
            f"Seeded {added_foods} new foods (total={total_foods}), "
            f"{added_ex} new exercises (total={total_ex}), demo user: {user.id} ({profile.goal})"
        )


if __name__ == "__main__":
    main()
