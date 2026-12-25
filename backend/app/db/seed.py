from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db.models import Profile, User
from app.db.session import SessionLocal, init_db

DEMO_USER_ID = "demo-arun"

ARUN_STANDING_CONSTRAINTS = {
    "time_min": 60,
    "gym_ok": True,
    "equipment": ["gym_full", "dumbbells", "bodyweight"],
    "dinner_budget_inr": 120,
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_demo_user(db: Session) -> tuple[User, Profile]:
    user = db.get(User, DEMO_USER_ID)
    if user is None:
        user = User(
            id=DEMO_USER_ID,
            label="Arun (Chennai Hostel — Synthetic Demo)",
            is_synthetic=True,
            created_at=utc_now_iso(),
        )
        db.add(user)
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
    db.refresh(user)
    db.refresh(profile)
    return user, profile


def main() -> None:
    init_db()
    with SessionLocal() as db:
        user, profile = ensure_demo_user(db)
        print(f"Seeded demo user: {user.id} ({user.label}), goal={profile.goal}, synthetic={user.is_synthetic}")


if __name__ == "__main__":
    main()
