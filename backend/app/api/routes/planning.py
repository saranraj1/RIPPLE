from __future__ import annotations

from app.api.routes.common import *  # noqa: F401,F403
from app.api.routes.common import (  # noqa: F401
    _DUMMY_SCRYPT_HASH,
    _build_session_payload,
    _check_rate_limit,
    _client_ip,
    _hash_password,
    _persist_new_plan,
    _promo_key,
    _read_upload_bounded,
    _require_consent,
    _require_user,
    _sanitize_upload_filename,
    _sign_session_token,
    _user_price_override_map,
    _utc_today_iso,
    _validate_iso_date,
    _verify_password,
    _verify_session_token,
)

router = APIRouter()


def _ensure_workout_rotation(db: Session, user_id: str, plan: dict[str, Any] | None) -> dict[str, Any] | None:
    """Attach guilt-free A->B->C rotation metadata to older cached plans that predate it."""
    if not isinstance(plan, dict):
        return plan
    workout = plan.get("workout")
    if isinstance(workout, dict) and not workout.get("rotation"):
        from app.exercise.planner import next_rotation_slot

        rotation = next_rotation_slot(db, user_id)
        workout["rotation"] = rotation
        workout["rotation_slot"] = rotation["slot"]
    return plan

@router.get("/plan/today")
def get_plan_today(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    latest = db.scalars(
        select(Plan).where(Plan.user_id == user.id).order_by(Plan.created_at.desc()).limit(1)
    ).first()
    if latest is None:
        return {**_persist_new_plan(db, user.id), "is_stale": False}
    current_snapshot = build_snapshot(db, user.id)
    prev = db.get(Plan, latest.previous_plan_id) if latest.previous_plan_id else None
    plan_data = _ensure_workout_rotation(db, user.id, json.loads(latest.plan_json))
    return {
        "plan_id": latest.id,
        "snapshot_hash": latest.snapshot_hash,
        "rules_version": latest.rules_version,
        "is_stale": latest.snapshot_hash != current_snapshot.snapshot_hash,
        "plan": plan_data,
        "previous_plan": json.loads(prev.plan_json) if prev else None,
        "diff": json.loads(latest.diff_json),
        "trace": json.loads(latest.trace_json),
    }


@router.post("/plan/replan")
def replan_today(
    body: ReplanRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    _check_rate_limit("plan_replan", f"{user.id}:{_client_ip(request)}", max_requests=30, window_seconds=60.0)
    if body.gym_ok is not None:
        append_event(
            db,
            user_id=user.id,
            event_type="constraint_set",
            payload={"type": "gym_ok", "value": body.gym_ok, "scope": "today", "applies_to": "workout"},
            provenance="user_stated",
        )
    if body.time_min is not None:
        append_event(
            db,
            user_id=user.id,
            event_type="constraint_set",
            payload={"type": "time_min", "value": body.time_min, "scope": "today", "applies_to": "workout"},
            provenance="user_stated",
        )
    if body.daily_budget_inr is not None:
        daily = round(float(body.daily_budget_inr), 1)
        b_cap = round(daily * (45.0 / 180.0))
        l_cap = round(daily * (65.0 / 180.0))
        d_cap = max(10.0, round(daily - b_cap - l_cap, 1))
        try:
            standing = json.loads(_profile.standing_constraints_json or "{}")
            if not isinstance(standing, dict):
                standing = {}
        except (TypeError, ValueError):
            standing = {}
        standing["breakfast_budget_inr"] = float(b_cap)
        standing["lunch_budget_inr"] = float(l_cap)
        _profile.standing_constraints_json = json.dumps(standing)
        append_event(
            db,
            user_id=user.id,
            event_type="constraint_set",
            payload={"type": "budget_inr", "value": d_cap, "scope": "today", "applies_to": "dinner"},
            provenance="user_stated",
        )
    elif body.budget_inr is not None:
        append_event(
            db,
            user_id=user.id,
            event_type="constraint_set",
            payload={"type": "budget_inr", "value": body.budget_inr, "scope": "today", "applies_to": "dinner"},
            provenance="user_stated",
        )
    db.flush()
    return _persist_new_plan(db, user.id, missed_workout=body.missed_workout)


@router.post("/plan/simulate")
def simulate_plan(
    body: SimulateRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Strictly read-only what-if simulation over the deterministic Ripple Planner.

    Never writes Event rows or persists Plan rows.
    """
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    _check_rate_limit("plan_simulate", f"{user.id}:{_client_ip(request)}", max_requests=60, window_seconds=60.0)
    base_snapshot = build_snapshot(db, user.id)
    latest = db.scalars(
        select(Plan).where(Plan.user_id == user.id).order_by(Plan.created_at.desc()).limit(1)
    ).first()
    current_plan = (
        _ensure_workout_rotation(db, user.id, json.loads(latest.plan_json))
        if latest
        else plan_day(db, base_snapshot)["plan"]
    )

    sim_constraints = base_snapshot.constraints.model_copy(deep=True)
    sim_readiness = base_snapshot.readiness.model_copy(deep=True)
    sim_diet = base_snapshot.diet_type
    applied_overrides: dict[str, Any] = {}

    if body.time_min is not None:
        sim_constraints.time_min = int(body.time_min)
        applied_overrides["time_min"] = int(body.time_min)
    if body.budget_inr is not None:
        sim_constraints.budget_inr = float(body.budget_inr)
        applied_overrides["budget_inr"] = float(body.budget_inr)
    if body.gym_ok is not None:
        sim_constraints.gym_ok = bool(body.gym_ok)
        applied_overrides["gym_ok"] = bool(body.gym_ok)
    if body.sleep_hours is not None:
        sim_readiness.sleep_hours = float(body.sleep_hours)
        applied_overrides["sleep_hours"] = float(body.sleep_hours)
    if body.diet_type is not None:
        sim_diet = body.diet_type
        applied_overrides["diet_type"] = body.diet_type
    if body.kitchen_mode is not None:
        applied_overrides["kitchen_mode"] = body.kitchen_mode
    if body.no_fridge is not None:
        applied_overrides["no_fridge"] = bool(body.no_fridge)

    sim_snapshot = base_snapshot.model_copy(
        update={
            "constraints": sim_constraints,
            "readiness": sim_readiness,
            "diet_type": sim_diet,
        }
    )
    sim_result = plan_day(
        db,
        sim_snapshot,
        previous_plan=current_plan,
        kitchen_mode=body.kitchen_mode,
        no_fridge=body.no_fridge,
    )
    return {
        "simulated": True,
        "persisted": False,
        "overrides": applied_overrides,
        "current_plan": current_plan,
        "plan": sim_result["plan"],
        "diff": sim_result["diff"],
        "trace": sim_result["trace"],
    }


@router.get("/plan/{plan_id}/trace")
def get_plan_trace(
    plan_id: str,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    row = db.get(Plan, plan_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Plan not found.")
    return {
        "plan_id": row.id,
        "snapshot_hash": row.snapshot_hash,
        "rules_version": row.rules_version,
        "trace": json.loads(row.trace_json),
    }




@router.get("/constraints/promotions")
def get_constraint_promotions(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    return {"items": detect_standing_promotions(db, user.id)}


@router.post("/constraints/promote")
def promote_constraint(
    body: ConstraintPromotionRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    if body.type not in {"time_min", "budget_inr", "gym_ok"}:
        raise HTTPException(status_code=400, detail="Unsupported constraint type for promotion.")

    standing = json.loads(profile.standing_constraints_json or "{}")
    key = _promo_key(body.type, body.value)
    dismissed = list(standing.get("dismissed_promotions") or [])

    if body.action == "dismiss":
        if key not in dismissed:
            dismissed.append(key)
        standing["dismissed_promotions"] = dismissed
        profile.standing_constraints_json = json.dumps(standing)
        db.commit()
        return {"promoted": False, "promotions": detect_standing_promotions(db, user.id)}

    # Accept: promote to standing default
    if body.type == "time_min":
        standing["time_min"] = int(body.value)
    elif body.type == "budget_inr":
        standing["dinner_budget_inr"] = float(body.value)
    elif body.type == "gym_ok":
        standing["gym_ok"] = bool(body.value)
    standing["dismissed_promotions"] = [k for k in dismissed if k != key]
    profile.standing_constraints_json = json.dumps(standing)
    append_event(
        db,
        user_id=user.id,
        event_type="constraint_set",
        payload={"type": body.type, "value": body.value, "scope": "standing"},
        provenance="user_stated",
    )
    db.flush()
    plan_bundle = _persist_new_plan(db, user.id)
    return {
        "promoted": True,
        "plan_bundle": plan_bundle,
        "promotions": detect_standing_promotions(db, user.id),
    }


