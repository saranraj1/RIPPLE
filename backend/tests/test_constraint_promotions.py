from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.context.events import append_event
from app.db.models import Profile
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods
from app.db.session import _make_engine, get_db, init_db
from app.main import app


@pytest.fixture()
def promo_ctx(tmp_path):
    engine = _make_engine(f"sqlite:///{(tmp_path / 'promo.db').as_posix()}")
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


def _seed_overrides(Session, count: int, ctype: str, value, *, day_offsets: list[int] | None = None):
    now = datetime.now(timezone.utc)
    offsets = day_offsets if day_offsets is not None else list(range(count))
    with Session() as db:
        for i in offsets:
            append_event(
                db,
                user_id=DEMO_USER_ID,
                event_type="constraint_set",
                payload={"type": ctype, "value": value, "scope": "today"},
                occurred_at=(now - timedelta(days=i)).isoformat(),
            )
        db.commit()


def test_promotion_requires_three_recent_overrides(promo_ctx):
    client, Session = promo_ctx
    _seed_overrides(Session, 2, "time_min", 30, day_offsets=[0, 1])
    assert client.get("/api/constraints/promotions").json()["items"] == []

    # Same-day duplicate override must NOT trigger a 14-day promotion
    _seed_overrides(Session, 1, "time_min", 30, day_offsets=[0])
    assert client.get("/api/constraints/promotions").json()["items"] == []

    # Third distinct UTC day triggers the promotion
    _seed_overrides(Session, 1, "time_min", 30, day_offsets=[2])
    items = client.get("/api/constraints/promotions").json()["items"]
    assert len(items) == 1
    assert items[0]["key"] == "time_min:30"
    assert items[0]["count"] == 3


def test_accept_promotes_to_standing_default_and_clears_prompt(promo_ctx):
    client, Session = promo_ctx
    _seed_overrides(Session, 3, "budget_inr", 70)
    res = client.post("/api/constraints/promote", json={"type": "budget_inr", "value": 70, "action": "accept"})
    assert res.status_code == 200
    assert res.json()["promoted"] is True
    assert res.json()["promotions"] == []

    with Session() as db:
        prof = db.get(Profile, DEMO_USER_ID)
        standing = json.loads(prof.standing_constraints_json)
        assert standing["dinner_budget_inr"] == 70.0


def test_dismiss_suppresses_promotion(promo_ctx):
    client, Session = promo_ctx
    _seed_overrides(Session, 4, "gym_ok", False)
    res = client.post("/api/constraints/promote", json={"type": "gym_ok", "value": False, "action": "dismiss"})
    assert res.status_code == 200
    assert res.json()["promoted"] is False
    assert res.json()["promotions"] == []
