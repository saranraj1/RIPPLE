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

@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "sarvam_mode": settings.sarvam_mode()}


@router.post("/session/demo")
def start_demo_session(response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not settings.enable_demo:
        raise HTTPException(status_code=403, detail="Demo session is disabled in this environment.")
    user = db.get(User, DEMO_USER_ID)
    profile = db.get(Profile, DEMO_USER_ID)
    if user is None or profile is None:
        user, profile = ensure_demo_user(db)
    else:
        if db.scalar(select(Food.id).limit(1)) is None:
            seed_foods(db)
        if db.scalar(select(Exercise.id).limit(1)) is None:
            seed_exercises(db)
    return _build_session_payload(db, user, profile, response)


@router.get("/session/me")
def get_current_session(
    response: Response,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    return _build_session_payload(db, user, profile, response)


@router.get("/languages")
def list_languages() -> dict[str, Any]:
    return {"items": SUPPORTED_LANGUAGES}


@router.post("/onboarding/parse")
async def parse_onboarding(body: OnboardingParseRequest, request: Request) -> dict[str, Any]:
    """Extract structured first-time onboarding details using Sarvam 105B (never mutates DB)."""
    _check_rate_limit("onboarding_parse", _client_ip(request), max_requests=10, window_seconds=60.0)
    if settings.sarvam_mode() != "live":
        return {
            "ok": False,
            "fallback": "manual",
            "error": "Sarvam API is in manual fallback mode. Please fill in the quick form below.",
            "proposal": None,
        }
    try:
        return await extract_onboarding_profile(
            body.text,
            preferred_language=body.preferred_language,
        )
    except (SarvamQuotaError, SarvamRateLimitError, SarvamUnavailableError, SarvamRequestError, RuntimeError):
        return {
            "ok": False,
            "fallback": "manual",
            "error": "Could not parse automatically right now. Please fill in the quick form below.",
            "proposal": None,
        }


@router.post("/auth/register")
def register_user(
    body: AuthRegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _check_rate_limit("auth_register", _client_ip(request), max_requests=10, window_seconds=60.0)
    uname = body.username.strip().lower()
    if uname == DEMO_USER_ID:
        raise HTTPException(status_code=400, detail="That username is reserved for the demo account.")
    existing = db.scalar(select(User).where(User.username == uname))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Username is already taken. Please sign in or pick another.")

    if db.scalar(select(Food.id).limit(1)) is None:
        seed_foods(db)
    if db.scalar(select(Exercise.id).limit(1)) is None:
        seed_exercises(db)

    now = utc_now_iso()
    user_id = f"usr_{uuid.uuid4().hex[:16]}"
    lang = normalize_language_code(body.preferred_language)
    allowed_eq = {"gym_full", "dumbbells", "bodyweight"}
    eq_clean = [e for e in body.equipment if e in allowed_eq] or (
        ["gym_full"] if body.gym_ok else ["bodyweight"]
    )
    standing = {
        "time_min": int(body.time_min),
        "dinner_budget_inr": float(body.dinner_budget_inr),
        "gym_ok": bool(body.gym_ok),
        "equipment": eq_clean,
        "preferred_exercises": [],
    }
    user = User(
        id=user_id,
        label=(body.label.strip() or uname),
        username=uname,
        password_hash=_hash_password(body.password),
        is_synthetic=False,
        created_at=now,
    )
    profile = Profile(
        user_id=user_id,
        age=body.age,
        height_cm=body.height_cm,
        weight_kg=body.weight_kg,
        goal=body.goal,
        diet_type=body.diet_type,
        allergens_json=json.dumps([a.strip().lower() for a in body.allergens if a.strip()][:10]),
        experience_level=body.experience_level,
        preferred_language=lang,
        standing_constraints_json=json.dumps(standing),
        consent_sarvam_at=now if body.consent_sarvam else None,
    )
    try:
        db.add(user)
        db.flush()
        db.add(profile)
        db.flush()

        for region in body.pain_regions[:8]:
            r = region.strip().lower()[:40]
            if r:
                append_event(
                    db,
                    user_id=user_id,
                    event_type="safety_flag_raised",
                    payload={"region": r, "source": "onboarding"},
                    provenance="user_stated",
                )
        plan_bundle = _persist_new_plan(db, user_id, commit=False)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username is already taken. Please sign in or pick another.",
        ) from exc
    except Exception:
        db.rollback()
        raise

    payload = _build_session_payload(db, user, profile, response)
    payload["plan_bundle"] = plan_bundle
    return payload


@router.post("/auth/login")
def login_user(
    body: AuthLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _check_rate_limit("auth_login", _client_ip(request), max_requests=15, window_seconds=60.0)
    uname = body.username.strip().lower()
    _check_rate_limit("auth_login_user", uname, max_requests=10, window_seconds=60.0)
    user = db.scalar(select(User).where(User.username == uname))
    if user is None:
        _verify_password(body.password, _DUMMY_SCRYPT_HASH)
        raise HTTPException(status_code=401, detail="Invalid username or passcode.")
    if not _verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or passcode.")
    profile = db.get(Profile, user.id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return _build_session_payload(db, user, profile, response)


@router.post("/auth/logout")
def logout_user(response: Response) -> dict[str, bool]:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
    )
    return {"logged_out": True}


@router.put("/profile/language")
def update_preferred_language(
    body: LanguageUpdateRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    _user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    lang = normalize_language_code(body.preferred_language)
    profile.preferred_language = lang
    db.commit()
    return {"preferred_language": lang}


@router.post("/safety/clear")
def clear_safety_flag(
    body: SafetyClearRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Explicitly clear active pain/safety flags and recalculate today's plan."""
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    payload: dict[str, Any] = {"region": body.region.strip().lower()} if body.region and body.region.strip() else {"clear_all": True}
    append_event(
        db,
        user_id=user.id,
        event_type="safety_flag_cleared",
        payload=payload,
        provenance="user_stated",
    )
    db.flush()
    return _persist_new_plan(db, user.id)


def _serialize_profile(db: Session, user: User, profile: Profile) -> dict[str, Any]:
    snapshot = build_snapshot(db, user.id)
    events = list_user_events(db, user.id)
    try:
        allergens = json.loads(profile.allergens_json or "[]")
        if not isinstance(allergens, list):
            allergens = []
    except (TypeError, ValueError):
        allergens = []
    try:
        standing = json.loads(profile.standing_constraints_json or "{}")
        if not isinstance(standing, dict):
            standing = {}
    except (TypeError, ValueError):
        standing = {}
    return {
        "user_id": user.id,
        "username": user.username,
        "label": user.label,
        "is_synthetic": user.is_synthetic,
        "consent_sarvam_at": profile.consent_sarvam_at,
        "age": profile.age,
        "height_cm": profile.height_cm,
        "weight_kg": profile.weight_kg,
        "goal": profile.goal,
        "diet_type": profile.diet_type,
        "allergens": allergens,
        "experience_level": profile.experience_level,
        "preferred_language": normalize_language_code(profile.preferred_language),
        "standing_constraints": standing,
        "snapshot_hash": snapshot.snapshot_hash,
        "snapshot": snapshot.model_dump(),
        "events": events,
    }


@router.get("/me/profile")
def get_profile(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    return _serialize_profile(db, user, profile)


@router.patch("/me/profile")
def update_profile(
    body: ProfileUpdateRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Update editable user profile fields and recalculate today's plan immediately."""
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    _check_rate_limit("profile_update", f"{user.id}:{_client_ip(request)}", max_requests=30, window_seconds=60.0)

    fields_set = body.model_fields_set
    if "label" in fields_set and body.label is not None:
        user.label = body.label
    if "age" in fields_set:
        profile.age = body.age
    if "height_cm" in fields_set:
        profile.height_cm = body.height_cm
    if "weight_kg" in fields_set:
        profile.weight_kg = body.weight_kg
    if "goal" in fields_set and body.goal is not None:
        profile.goal = body.goal
    if "experience_level" in fields_set and body.experience_level is not None:
        profile.experience_level = body.experience_level
    if "diet_type" in fields_set and body.diet_type is not None:
        profile.diet_type = body.diet_type
    if "allergens" in fields_set and body.allergens is not None:
        profile.allergens_json = json.dumps(body.allergens)
    if "preferred_language" in fields_set and body.preferred_language is not None:
        profile.preferred_language = normalize_language_code(body.preferred_language)

    try:
        standing = json.loads(profile.standing_constraints_json or "{}")
        if not isinstance(standing, dict):
            standing = {}
    except (TypeError, ValueError):
        standing = {}

    if "time_min" in fields_set and body.time_min is not None:
        standing["time_min"] = int(body.time_min)
    if "dinner_budget_inr" in fields_set and body.dinner_budget_inr is not None:
        standing["dinner_budget_inr"] = float(body.dinner_budget_inr)
    if "gym_ok" in fields_set and body.gym_ok is not None:
        standing["gym_ok"] = bool(body.gym_ok)
    if "equipment" in fields_set and body.equipment is not None:
        standing["equipment"] = list(body.equipment)
        if "gym_ok" not in fields_set or body.gym_ok is None:
            standing["gym_ok"] = "gym_full" in body.equipment
    if "kitchen_mode" in fields_set and body.kitchen_mode is not None:
        standing["kitchen_mode"] = body.kitchen_mode
    if "no_fridge" in fields_set and body.no_fridge is not None:
        standing["no_fridge"] = bool(body.no_fridge)

    profile.standing_constraints_json = json.dumps(standing)
    db.flush()
    plan_bundle = _persist_new_plan(db, user.id)
    return {
        "profile": _serialize_profile(db, user, profile),
        "plan_bundle": plan_bundle,
    }


@router.post("/consent")
def record_consent(
    body: ConsentRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    profile.consent_sarvam_at = utc_now_iso() if body.accepted else None
    db.commit()
    return {"accepted": body.accepted, "consent_sarvam_at": profile.consent_sarvam_at}


@router.delete("/me")
def delete_me(
    response: Response,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    if user.id == DEMO_USER_ID and settings.is_production:
        raise HTTPException(status_code=403, detail="The shared demo account cannot be deleted in production.")
    db.delete(user)
    db.commit()
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
    )
    return {"deleted": True, "user_id": user.id}


