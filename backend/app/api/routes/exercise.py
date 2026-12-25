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
        raw_region = pain_item.region
        if raw_region and raw_region.strip():
            append_event(
                db,
                user_id=user.id,
                event_type="safety_flag_raised",
                payload={"region": raw_region.strip().lower()[:40]},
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


ALL_MUSCLES: tuple[str, ...] = (
    "chest",
    "back",
    "shoulders",
    "rear_delt",
    "biceps",
    "triceps",
    "forearms",
    "core",
    "glutes",
    "quads",
    "hamstrings",
    "legs",
    "calves",
)

REGION_TO_MUSCLES: dict[str, set[str]] = {
    "shoulder": {"shoulders", "rear_delt"},
    "shoulders": {"shoulders", "rear_delt"},
    "rotator": {"shoulders", "rear_delt"},
    "knee": {"quads", "legs"},
    "knees": {"quads", "legs"},
    "leg": {"quads", "hamstrings", "legs", "calves"},
    "legs": {"quads", "hamstrings", "legs", "calves"},
    "quad": {"quads", "legs"},
    "quads": {"quads", "legs"},
    "hamstring": {"hamstrings", "legs"},
    "hamstrings": {"hamstrings", "legs"},
    "calf": {"calves"},
    "calves": {"calves"},
    "back": {"back"},
    "lower_back": {"back", "core"},
    "lower back": {"back", "core"},
    "spine": {"back", "core"},
    "chest": {"chest"},
    "pec": {"chest"},
    "wrist": {"forearms"},
    "wrists": {"forearms"},
    "elbow": {"biceps", "triceps", "forearms"},
    "bicep": {"biceps"},
    "tricep": {"triceps"},
    "glute": {"glutes"},
    "glutes": {"glutes"},
    "hip": {"glutes", "core"},
    "core": {"core"},
    "abs": {"core"},
}


def _map_region_tokens(region_str: str) -> set[str]:
    norm = region_str.strip().lower().replace("-", " ")
    hits: set[str] = set()
    for key, muscles in REGION_TO_MUSCLES.items():
        if key in norm:
            hits.update(muscles)
    return hits


@router.get("/exercise/muscle-state")
def get_muscle_state(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Deterministic state map for all 13 DB muscles: pain > sore > targeted > recent > ready."""
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    snap = build_snapshot(db, user.id)
    latest = db.scalars(
        select(Plan).where(Plan.user_id == user.id).order_by(Plan.created_at.desc()).limit(1)
    ).first()
    plan_data = json.loads(latest.plan_json) if latest else None
    workout_items = (plan_data or {}).get("workout", {}).get("items", [])

    pain_muscles: set[str] = set()
    pain_regions: list[str] = []
    for p in snap.readiness.pain:
        reg = str(p.get("region") or "").strip()
        if reg:
            pain_regions.append(reg)
            pain_muscles.update(_map_region_tokens(reg))

    sore_muscles: set[str] = set()
    for s in snap.readiness.soreness:
        lvl = s.get("level")
        try:
            if lvl is None or float(lvl) < 3:
                continue
        except (TypeError, ValueError):
            continue
        reg = str(s.get("region") or "").strip()
        if reg:
            sore_muscles.update(_map_region_tokens(reg))

    targeted_muscles: set[str] = set()
    for ex in workout_items:
        for m in ex.get("primary_muscles") or []:
            targeted_muscles.add(str(m).strip().lower())

    recent_muscles: set[str] = {str(m).strip().lower() for m in (snap.recent_muscles or [])}

    states: dict[str, dict[str, str]] = {}
    for m in ALL_MUSCLES:
        if m in pain_muscles:
            states[m] = {"state": "pain", "reason": "Pain flag active (R8 safety exclusion)"}
        elif m in sore_muscles:
            states[m] = {"state": "sore", "reason": "Soreness logged (>= 3/10)"}
        elif m in targeted_muscles:
            states[m] = {"state": "targeted", "reason": "Targeted in today's workout"}
        elif m in recent_muscles:
            states[m] = {"state": "recent", "reason": "Trained within last 72h"}
        else:
            states[m] = {"state": "ready", "reason": "Ready / no active flags"}

    return {
        "muscles": states,
        "pain_regions": pain_regions,
        "readiness_level": (plan_data or {}).get("readiness", {}).get("level", "green"),
    }


@router.post("/safety/flag")
def flag_safety_pain(
    body: SafetyFlagRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Quick tap-to-flag pain region (mirrors voice pain extraction -> triggers R8)."""
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    region = body.region.strip().lower()
    append_event(
        db,
        user_id=user.id,
        event_type="safety_flag_raised",
        payload={"region": region, "severity": "moderate", "source": "muscle_map"},
        provenance="user_stated",
    )
    db.flush()
    return _persist_new_plan(db, user.id)


ALL_MUSCLES: tuple[str, ...] = (
    "chest",
    "back",
    "shoulders",
    "rear_delt",
    "biceps",
    "triceps",
    "forearms",
    "core",
    "glutes",
    "quads",
    "hamstrings",
    "legs",
    "calves",
)

# Maps pain/soreness region keywords to the 13 exercise muscle keys
REGION_TO_MUSCLES: dict[str, set[str]] = {
    "shoulder": {"shoulders", "rear_delt"},
    "shoulders": {"shoulders", "rear_delt"},
    "rotator": {"shoulders", "rear_delt"},
    "knee": {"quads", "legs"},
    "knees": {"quads", "legs"},
    "leg": {"quads", "hamstrings", "legs", "calves"},
    "legs": {"quads", "hamstrings", "legs", "calves"},
    "quad": {"quads", "legs"},
    "quads": {"quads", "legs"},
    "hamstring": {"hamstrings", "legs"},
    "hamstrings": {"hamstrings", "legs"},
    "calf": {"calves"},
    "calves": {"calves"},
    "back": {"back"},
    "lower_back": {"back", "core"},
    "lower back": {"back", "core"},
    "spine": {"back", "core"},
    "chest": {"chest"},
    "pec": {"chest"},
    "wrist": {"forearms"},
    "wrists": {"forearms"},
    "elbow": {"biceps", "triceps", "forearms"},
    "bicep": {"biceps"},
    "tricep": {"triceps"},
    "glute": {"glutes"},
    "glutes": {"glutes"},
    "hip": {"glutes", "core"},
    "core": {"core"},
    "abs": {"core"},
}


def _map_region_tokens(region_str: str) -> set[str]:
    norm = region_str.strip().lower().replace("-", " ")
    hits: set[str] = set()
    for key, muscles in REGION_TO_MUSCLES.items():
        if key in norm:
            hits.update(muscles)
    return hits


@router.get("/exercise/muscle-state")
def get_muscle_state(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Deterministic state map for all 13 DB muscles: pain > sore > targeted > recent > ready."""
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    snap = build_snapshot(db, user.id)
    latest = db.scalars(
        select(Plan).where(Plan.user_id == user.id).order_by(Plan.created_at.desc()).limit(1)
    ).first()
    plan_data = json.loads(latest.plan_json) if latest else None
    workout_items = (plan_data or {}).get("workout", {}).get("items", [])

    pain_muscles: set[str] = set()
    pain_regions: list[str] = []
    for p in snap.readiness.pain:
        reg = str(p.get("region") or "").strip()
        if reg:
            pain_regions.append(reg)
            pain_muscles.update(_map_region_tokens(reg))

    sore_muscles: set[str] = set()
    for s in snap.readiness.soreness:
        lvl = s.get("level")
        try:
            if lvl is None or float(lvl) < 3:
                continue
        except (TypeError, ValueError):
            continue
        reg = str(s.get("region") or "").strip()
        if reg:
            sore_muscles.update(_map_region_tokens(reg))

    targeted_muscles: set[str] = set()
    for ex in workout_items:
        for m in ex.get("primary_muscles") or []:
            targeted_muscles.add(str(m).strip().lower())

    recent_muscles: set[str] = {str(m).strip().lower() for m in (snap.recent_muscles or [])}

    states: dict[str, dict[str, str]] = {}
    for m in ALL_MUSCLES:
        if m in pain_muscles:
            states[m] = {"state": "pain", "reason": "Pain flag active (R8 safety exclusion)"}
        elif m in sore_muscles:
            states[m] = {"state": "sore", "reason": "Soreness logged (>= 3/10)"}
        elif m in targeted_muscles:
            states[m] = {"state": "targeted", "reason": "Targeted in today's workout"}
        elif m in recent_muscles:
            states[m] = {"state": "recent", "reason": "Trained within last 72h"}
        else:
            states[m] = {"state": "ready", "reason": "Ready / no active flags"}

    return {
        "muscles": states,
        "pain_regions": pain_regions,
        "readiness_level": (plan_data or {}).get("readiness", {}).get("level", "green"),
    }


@router.post("/safety/flag")
def flag_safety_pain(
    body: SafetyFlagRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Quick tap-to-flag pain region (mirrors voice pain extraction -> triggers R8)."""
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    region = body.region.strip().lower()
    append_event(
        db,
        user_id=user.id,
        event_type="safety_flag_raised",
        payload={"region": region, "severity": "moderate", "source": "muscle_map"},
        provenance="user_stated",
    )
    db.flush()
    return _persist_new_plan(db, user.id)


# --- Day 4: Progress & Bulbul v3 TTS Routes ---

