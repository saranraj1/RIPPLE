from __future__ import annotations

from app.api.routes.common import *  # noqa: F401,F403
from app.api.routes.common import (  # noqa: F401
    _DUMMY_SCRYPT_HASH,
    _build_session_payload,
    _check_rate_limit,
    _client_ip,
    _hash_password,
    _persist_new_plan,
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

@router.post("/readiness")
def report_readiness(
    body: ReadinessInputRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    ev = append_event(
        db,
        user_id=user.id,
        event_type="readiness_reported",
        payload=body.model_dump(),
        provenance="user_stated",
    )
    for pain_item in body.pain:
        raw_region = pain_item.get("region")
        if isinstance(raw_region, str) and raw_region.strip():
            append_event(
                db,
                user_id=user.id,
                event_type="safety_flag_raised",
                payload={"region": raw_region.strip()[:40]},
                provenance="user_stated",
            )
    db.flush()
    return {"event_id": ev.id, **_persist_new_plan(db, user.id)}




@router.post("/workouts/{plan_id}/sets")
def log_workout_set(
    plan_id: str,
    body: SetLogRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    plan_row = db.get(Plan, plan_id)
    if plan_row is None or plan_row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Plan not found.")
    if db.get(Exercise, body.exercise_id) is None:
        raise HTTPException(status_code=404, detail=f"Exercise not found: {body.exercise_id}")
    ev = append_event(
        db,
        user_id=user.id,
        event_type="workout_logged",
        payload={"plan_id": plan_id, **body.model_dump()},
        provenance="user_stated",
    )
    db.commit()
    return {"event_id": ev.id}


@router.get("/exercises")
def list_exercises(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.scalars(select(Exercise).order_by(Exercise.movement_pattern.asc(), Exercise.name.asc())).all()
    items = [
        {
            "id": ex.id,
            "name": ex.name,
            "movement_pattern": ex.movement_pattern,
            "equipment": json.loads(ex.equipment_json or "[]"),
            "home_suitable": ex.home_suitable,
            "is_compound": ex.is_compound,
            "risk_tags": json.loads(ex.risk_tags_json or "[]"),
            "cues": ex.cues,
        }
        for ex in rows
    ]
    return {"total": len(items), "items": items}


@router.put("/me/exercises")
def update_preferred_exercises(
    body: ExercisePreferencesRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    valid_ids = set(db.scalars(select(Exercise.id)).all())
    cleaned = sorted({eid.strip() for eid in body.preferred_exercises if eid.strip() in valid_ids})
    standing = json.loads(profile.standing_constraints_json or "{}")
    standing["preferred_exercises"] = cleaned
    profile.standing_constraints_json = json.dumps(standing)
    db.flush()
    plan_bundle = _persist_new_plan(db, user.id)
    return {"preferred_exercises": cleaned, "plan_bundle": plan_bundle}




@router.post("/feedback")
def submit_feedback(
    body: FeedbackRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    plan_row = db.get(Plan, body.plan_id)
    if plan_row is None or plan_row.user_id != user.id:
        raise HTTPException(status_code=404, detail="Plan not found.")
    row = RecommendationFeedback(
        id=f"fb_{uuid.uuid4().hex[:16]}",
        user_id=user.id,
        plan_id=body.plan_id,
        target_type=body.target_type,
        target_id=body.target_id,
        action=body.action,
        reason=body.reason,
        created_at=utc_now_iso(),
    )
    db.add(row)
    db.commit()
    return {"id": row.id}


# --- Day 4: Progress & Bulbul v3 TTS Routes ---

