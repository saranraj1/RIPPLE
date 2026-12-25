from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
import secrets
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Cookie, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.context.events import append_event, list_user_events
from app.context.promotions import _promo_key, detect_standing_promotions
from app.context.snapshot import build_snapshot
from app.core.config import settings
from app.core.languages import SUPPORTED_LANGUAGES, normalize_language_code
from app.db.models import (
    DayStatus,
    Event,
    Exercise,
    Food,
    Interpretation,
    Plan,
    Profile,
    RecommendationFeedback,
    User,
    UserFoodPriceOverride,
)
from app.db.seed import DEMO_USER_ID, ensure_demo_user, seed_exercises, seed_foods, utc_now_iso
from app.db.session import get_db
from app.interpret.extraction import extract_proposal
from app.interpret.food_resolver import resolve_meal_items, search_foods
from app.interpret.onboarding import extract_onboarding_profile
from app.interpret.schemas import RippleExtractionProposal
from app.nutrition.assessment import assess_nutrition_window
from app.nutrition.calculator import calculate_day_nutrition
from app.planner.ripple import plan_day
from app.sarvam.client import (
    SarvamError,
    SarvamQuotaError,
    SarvamRateLimitError,
    SarvamRequestError,
    SarvamUnavailableError,
)
from app.sarvam.checkin_agent import CheckInStep, combine_checkin_transcript, run_checkin_turn
from app.sarvam.dictate import dictate_audio
from app.sarvam.doc_ai import ALLOWED_DOC_MIME_TYPES, parse_document_with_sarvam
from app.sarvam.prism import deterministic_triage_fallback, triage_input_with_prism
from app.sarvam.stt import transcribe_audio
from app.sarvam.token_factory import deterministic_weekly_recap, generate_weekly_recap
from app.sarvam.translate import translate_text
from app.sarvam.tts import synthesize_speech_cached

router = APIRouter(prefix="/api")


class ConsentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accepted: bool


class InterpretRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=2000)


SESSION_COOKIE_NAME = "ripple_session"
_RATE_LIMIT_LOCK = threading.Lock()
_RATE_LIMIT_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_DUMMY_SCRYPT_HASH = f"scrypt${'0' * 32}${'0' * 64}"


def _check_rate_limit(bucket: str, key: str, max_requests: int, window_seconds: float) -> None:
    now = time.monotonic()
    cutoff = now - window_seconds
    full_key = f"{bucket}:{key}"
    with _RATE_LIMIT_LOCK:
        dq = _RATE_LIMIT_BUCKETS[full_key]
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= max_requests:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please wait a moment and try again.",
            )
        dq.append(now)


def _client_ip(request: Request | None) -> str:
    if request is None:
        return "unknown"
    if request.client and request.client.host:
        return request.client.host
    return "unknown"
AUDIO_READ_CHUNK_BYTES = 65536  # 64 KB
ALLOWED_AUDIO_MIME_TYPES = {
    "audio/webm",
    "audio/mp4",
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/ogg",
    "audio/flac",
    "audio/m4a",
    "audio/aac",
}


class ResolvedMealItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name_as_said: str = Field(min_length=1, max_length=200)
    food_id: str | None = Field(default=None, max_length=64)
    food_name: str | None = Field(default=None, max_length=200)
    qty: float | None = Field(default=None, gt=0, le=50)
    unit: str | None = Field(default=None, max_length=40)
    slot: str | None = Field(default=None, max_length=32)
    status: str | None = Field(default=None, max_length=32)
    confidence: float | None = Field(default=None, ge=0, le=100)
    candidates: list[dict[str, Any]] | None = Field(default=None, max_length=10)


class ConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    edited_proposal: RippleExtractionProposal
    resolved_meals: list[ResolvedMealItemRequest] | None = Field(default=None, max_length=30)


class MealLogItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    food_id: str = Field(min_length=1, max_length=64)
    qty: float = Field(gt=0, le=50)
    unit: str | None = Field(default=None, max_length=40)


class MealLogRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slot: str = Field(default="snack", max_length=32)
    items: list[MealLogItemRequest] = Field(min_length=1, max_length=30)
    date: str | None = Field(default=None, max_length=32)


class DayCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date: str = Field(min_length=8, max_length=32)
    is_complete: bool


class ReadinessInputRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    fatigue: int | None = Field(default=None, ge=0, le=10)
    soreness: list[dict[str, Any]] = Field(default_factory=list, max_length=15)
    pain: list[dict[str, Any]] = Field(default_factory=list, max_length=15)


class ReplanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gym_ok: bool | None = None
    time_min: int | None = Field(default=None, ge=10, le=180)
    budget_inr: float | None = Field(default=None, ge=10, le=5000)
    missed_workout: bool = False


class SetLogRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exercise_id: str = Field(min_length=1, max_length=64)
    set_num: int = Field(ge=1, le=10)
    reps: int = Field(ge=1, le=100)
    weight_kg: float | None = Field(default=None, ge=0, le=500)
    rir: int | None = Field(default=None, ge=0, le=10)
    completed: bool = True


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan_id: str = Field(min_length=1, max_length=64)
    target_type: str = Field(min_length=1, max_length=32)
    target_id: str = Field(min_length=1, max_length=64)
    action: str = Field(pattern="^(accept|reject|swap|skip)$")
    reason: str | None = Field(default=None, max_length=300)


class ExercisePreferencesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preferred_exercises: list[str] = Field(default_factory=list, max_length=30)


class ConstraintPromotionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: str = Field(min_length=1, max_length=32)
    value: int | float | bool
    action: str = Field(pattern="^(accept|dismiss)$")

    @model_validator(mode="after")
    def _validate_value_for_type(self) -> ConstraintPromotionRequest:
        if self.type == "time_min":
            if isinstance(self.value, bool) or not isinstance(self.value, (int, float)):
                raise ValueError("time_min must be an integer between 10 and 180")
            if not math.isfinite(float(self.value)) or not (10 <= int(self.value) <= 180):
                raise ValueError("time_min must be between 10 and 180")
            self.value = int(self.value)
        elif self.type == "budget_inr":
            if isinstance(self.value, bool) or not isinstance(self.value, (int, float)):
                raise ValueError("budget_inr must be a finite number between 10 and 5000")
            fval = float(self.value)
            if not math.isfinite(fval) or not (10.0 <= fval <= 5000.0):
                raise ValueError("budget_inr must be between 10 and 5000")
            self.value = fval
        elif self.type == "gym_ok":
            if not isinstance(self.value, bool):
                raise ValueError("gym_ok must be a boolean")
        return self


class FoodPriceUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approx_price_inr: float = Field(gt=0, le=5000)


class TTSRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=2500)
    language_code: str = Field(default="ta-IN", max_length=16)
    speaker: str = Field(default="ratan", max_length=32)
    pace: float = Field(default=1.0, ge=0.5, le=2.0)
    translate: bool = False


class AuthLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.@-]+$")
    password: str = Field(min_length=4, max_length=128)


class AuthRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.@-]+$")
    password: str = Field(min_length=4, max_length=128)
    label: str = Field(default="", max_length=80)
    preferred_language: str = Field(default="ta-IN", max_length=16)
    goal: str = Field(default="muscle_gain", pattern="^(muscle_gain|fat_loss|general_fitness)$")
    experience_level: str = Field(default="beginner", pattern="^(beginner|intermediate)$")
    age: int | None = Field(default=None, ge=13, le=100)
    height_cm: float | None = Field(default=None, ge=100.0, le=250.0)
    weight_kg: float | None = Field(default=None, ge=25.0, le=300.0)
    diet_type: str = Field(default="eggetarian", pattern="^(veg|vegan|eggetarian|non_veg)$")
    allergens: list[str] = Field(default_factory=list, max_length=10)
    dinner_budget_inr: float = Field(default=120.0, ge=20.0, le=5000.0)
    gym_ok: bool = True
    equipment: list[str] = Field(default_factory=lambda: ["gym_full"], max_length=3)
    time_min: int = Field(default=45, ge=10, le=180)
    pain_regions: list[str] = Field(default_factory=list, max_length=8)
    consent_sarvam: bool = False


class OnboardingParseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=1200)
    preferred_language: str | None = Field(default=None, max_length=16)


class LanguageUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preferred_language: str = Field(min_length=2, max_length=16)


class SafetyClearRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    region: str | None = Field(default=None, max_length=40)


def _hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"), salt=salt.encode("utf-8"), n=16384, r=8, p=1, dklen=32
    ).hex()
    return f"scrypt${salt}${derived}"


def _verify_password(password: str, stored_hash: str | None) -> bool:
    if not stored_hash or not stored_hash.startswith("scrypt$"):
        return False
    parts = stored_hash.split("$", 2)
    if len(parts) != 3:
        return False
    _, salt, expected_hex = parts
    derived = hashlib.scrypt(
        password.encode("utf-8"), salt=salt.encode("utf-8"), n=16384, r=8, p=1, dklen=32
    ).hex()
    return hmac.compare_digest(derived, expected_hex)


def _build_session_payload(
    db: Session, user: User, profile: Profile, response: Response
) -> dict[str, Any]:
    snapshot = build_snapshot(db, user.id)
    events = list_user_events(db, user.id)
    session_token = _sign_session_token(user.id)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        max_age=settings.session_ttl_seconds,
    )
    return {
        "user_id": user.id,
        "session_token": session_token,
        "username": user.username,
        "label": user.label,
        "is_synthetic": user.is_synthetic,
        "profile": {
            "age": profile.age,
            "height_cm": profile.height_cm,
            "weight_kg": profile.weight_kg,
            "goal": profile.goal,
            "diet_type": profile.diet_type,
            "allergens": json.loads(profile.allergens_json or "[]"),
            "experience_level": profile.experience_level,
            "preferred_language": normalize_language_code(profile.preferred_language),
            "standing_constraints": json.loads(profile.standing_constraints_json or "{}"),
            "consent_sarvam_at": profile.consent_sarvam_at,
        },
        "snapshot_hash": snapshot.snapshot_hash,
        "snapshot": snapshot.model_dump(),
        "events": events,
    }


def _utc_today_iso() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _sign_session_token(user_id: str) -> str:
    exp = int(time.time()) + settings.session_ttl_seconds
    payload = f"{user_id}.{exp}"
    sig = hmac.new(
        settings.session_secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload}.{sig}"


def _verify_session_token(token: str) -> str | None:
    if not token or token.count(".") < 2:
        return None
    parts = token.rsplit(".", 2)
    if len(parts) != 3:
        return None
    user_id, exp_str, supplied_sig = parts
    if not user_id or not exp_str.isdigit() or not supplied_sig:
        return None
    if int(exp_str) < int(time.time()):
        return None
    payload = f"{user_id}.{exp_str}"
    expected_sig = hmac.new(
        settings.session_secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if hmac.compare_digest(supplied_sig, expected_sig):
        return user_id
    return None


def _extract_session_token(authorization: str | None, cookie_token: str | None) -> str | None:
    if isinstance(authorization, str) and authorization.strip():
        parts = authorization.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    if isinstance(cookie_token, str) and cookie_token.strip():
        return cookie_token.strip()
    return None


def _sanitize_upload_filename(raw_name: str | None) -> str:
    name = Path(raw_name or "recording.webm").name
    name = re.sub(r"[\x00-\x1f\x7f/\\]+", "_", name).strip()
    if not name or name in {".", ".."}:
        return "recording.webm"
    return name[:120]


def _user_price_override_map(db: Session, user_id: str) -> dict[str, float]:
    rows = db.scalars(
        select(UserFoodPriceOverride).where(UserFoodPriceOverride.user_id == user_id)
    ).all()
    return {row.food_id: row.approx_price_inr for row in rows}


def _persist_new_plan(db: Session, user_id: str, *, missed_workout: bool = False) -> dict[str, Any]:
    snapshot = build_snapshot(db, user_id)
    recent_plans = db.scalars(
        select(Plan).where(Plan.user_id == user_id).order_by(Plan.created_at.desc()).limit(5)
    ).all()
    # Prefer the most recent plan with a DIFFERENT snapshot_hash so rapid duplicate calls
    # never erase a real before->after diff (e.g. 28 min -> 12 min).
    prev_row = next((p for p in recent_plans if p.snapshot_hash != snapshot.snapshot_hash), None)
    if prev_row is None and recent_plans:
        prev_row = recent_plans[0]
    previous_plan = json.loads(prev_row.plan_json) if prev_row is not None else None
    result = plan_day(db, snapshot, previous_plan=previous_plan, missed_workout=missed_workout)
    plan_row = Plan(
        id=f"pln_{uuid.uuid4().hex[:16]}",
        user_id=user_id,
        date=_utc_today_iso(),
        snapshot_hash=snapshot.snapshot_hash,
        rules_version=snapshot.rules_version,
        previous_plan_id=prev_row.id if prev_row else None,
        snapshot_json=json.dumps(snapshot.model_dump(), ensure_ascii=False),
        plan_json=json.dumps(result["plan"], ensure_ascii=False),
        diff_json=json.dumps(result["diff"], ensure_ascii=False),
        trace_json=json.dumps(result["trace"], ensure_ascii=False),
        created_at=utc_now_iso(),
    )
    db.add(plan_row)
    db.commit()
    return {
        "plan_id": plan_row.id,
        "snapshot_hash": snapshot.snapshot_hash,
        "rules_version": snapshot.rules_version,
        "plan": result["plan"],
        "previous_plan": previous_plan,
        "diff": result["diff"],
        "trace": result["trace"],
    }


def _validate_iso_date(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid date format (expected YYYY-MM-DD): {value}") from exc


def _require_user(
    db: Session,
    user_id: str | None,
    authorization: str | None = None,
    ripple_session: str | None = None,
) -> tuple[User, Profile]:
    token = _extract_session_token(authorization, ripple_session)
    if token is not None:
        verified_uid = _verify_session_token(token)
        if verified_uid is None:
            raise HTTPException(status_code=401, detail="Invalid session token.")
        if user_id and user_id.strip() and user_id.strip() != verified_uid:
            raise HTTPException(status_code=401, detail="Session token does not match X-User-Id.")
        uid = verified_uid
    elif settings.is_production:
        raise HTTPException(status_code=401, detail="Authentication required.")
    else:
        uid = (user_id or DEMO_USER_ID).strip()

    user = db.get(User, uid)
    profile = db.get(Profile, uid)
    if user is None or profile is None:
        raise HTTPException(status_code=404, detail="User session not found. Start demo session first.")
    return user, profile


def _require_consent(profile: Profile) -> None:
    if not profile.consent_sarvam_at:
        raise HTTPException(
            status_code=403,
            detail="Explicit Sarvam AI consent is required before sending voice or text.",
        )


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
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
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
    db.commit()

    plan_bundle = _persist_new_plan(db, user_id)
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
    response.delete_cookie(key=SESSION_COOKIE_NAME)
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


@router.get("/me/profile")
def get_profile(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    snapshot = build_snapshot(db, user.id)
    events = list_user_events(db, user.id)
    return {
        "user_id": user.id,
        "label": user.label,
        "is_synthetic": user.is_synthetic,
        "consent_sarvam_at": profile.consent_sarvam_at,
        "goal": profile.goal,
        "diet_type": profile.diet_type,
        "allergens": json.loads(profile.allergens_json or "[]"),
        "experience_level": profile.experience_level,
        "snapshot_hash": snapshot.snapshot_hash,
        "snapshot": snapshot.model_dump(),
        "events": events,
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
    return {"deleted": True, "user_id": user.id}


@router.post("/voice/transcribe")
async def voice_transcribe(
    file: UploadFile = File(...),
    language_code: str = Form(default="unknown"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    _require_consent(profile)

    content_type = (file.content_type or "audio/webm").split(";")[0].strip().lower()
    if content_type not in ALLOWED_AUDIO_MIME_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio MIME type: {content_type}",
        )
    filename = _sanitize_upload_filename(file.filename)

    chunks: list[bytes] = []
    total_bytes = 0
    while True:
        chunk = await file.read(AUDIO_READ_CHUNK_BYTES)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > settings.max_audio_bytes:
            raise HTTPException(status_code=413, detail="Audio file exceeds upload size limit.")
        chunks.append(chunk)
    audio_bytes = b"".join(chunks)
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is empty.")

    try:
        return await transcribe_audio(
            audio_bytes,
            filename=filename,
            content_type=content_type,
            language_code=language_code,
        )
    except SarvamQuotaError as exc:
        raise HTTPException(status_code=402, detail=str(exc)) from exc
    except SarvamRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (SarvamRateLimitError, SarvamUnavailableError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/interpret")
async def interpret_text(
    body: InterpretRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    _require_consent(profile)

    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Input text cannot be empty.")

    try:
        result = await extract_proposal(text)
    except SarvamQuotaError as exc:
        raise HTTPException(
            status_code=402,
            detail={"message": str(exc), "fallback": "manual"},
        ) from exc
    except (SarvamRateLimitError, SarvamUnavailableError, SarvamRequestError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"message": str(exc), "fallback": "manual"},
        ) from exc

    interp_id = f"int_{uuid.uuid4().hex[:16]}"
    if not result["ok"]:
        row = Interpretation(
            id=interp_id,
            user_id=user.id,
            raw_text=text,
            proposal_json="{}",
            resolved_json="{}",
            status="failed",
            latency_ms=result["latency_ms"],
            created_at=utc_now_iso(),
        )
        db.add(row)
        db.commit()
        return {
            "interpretation_id": interp_id,
            "status": "failed",
            "fallback": "manual",
            "error": result["error"],
            "raw_text": text,
            "latency_ms": result["latency_ms"],
        }

    proposal: RippleExtractionProposal = result["proposal"]
    proposal_dict = proposal.model_dump()
    resolved_meals = await resolve_meal_items(db, proposal_dict.get("meal_items", []))
    row = Interpretation(
        id=interp_id,
        user_id=user.id,
        raw_text=text,
        proposal_json=json.dumps(proposal_dict, ensure_ascii=False),
        resolved_json=json.dumps({"meal_items": resolved_meals}, ensure_ascii=False),
        status="pending",
        latency_ms=result["latency_ms"],
        created_at=utc_now_iso(),
    )
    db.add(row)
    db.commit()

    return {
        "interpretation_id": interp_id,
        "status": "pending",
        "raw_text": text,
        "proposal": proposal_dict,
        "resolved_meals": resolved_meals,
        "needs_clarification": proposal.needs_clarification,
        "latency_ms": result["latency_ms"],
        "attempts": result["attempts"],
    }


@router.post("/interpret/{interpretation_id}/confirm")
def confirm_interpretation(
    interpretation_id: str,
    body: ConfirmRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    upd = db.execute(
        update(Interpretation)
        .where(
            Interpretation.id == interpretation_id,
            Interpretation.user_id == user.id,
            Interpretation.status == "pending",
        )
        .values(status="confirmed")
    )
    if upd.rowcount == 0:
        interp = db.get(Interpretation, interpretation_id)
        if interp is None or interp.user_id != user.id:
            raise HTTPException(status_code=404, detail="Interpretation not found.")
        if interp.status == "confirmed":
            raise HTTPException(status_code=409, detail="Interpretation already confirmed.")
        if interp.status == "failed":
            raise HTTPException(status_code=400, detail="Cannot confirm a failed interpretation.")
        raise HTTPException(status_code=409, detail=f"Interpretation cannot be confirmed in status '{interp.status}'.")

    interp = db.get(Interpretation, interpretation_id, populate_existing=True)
    assert interp is not None

    p = body.edited_proposal
    created_ids: list[str] = []

    if p.meal_items:
        stored_resolved = json.loads(interp.resolved_json or "{}").get("meal_items", [])
        if body.resolved_meals is not None:
            meal_payload_items = []
            for rm in body.resolved_meals:
                if rm.food_id is not None and db.get(Food, rm.food_id) is None:
                    raise HTTPException(status_code=422, detail=f"Unknown food_id in resolved_meals: {rm.food_id}")
                meal_payload_items.append(rm.model_dump(exclude_none=True))
        elif stored_resolved:
            meal_payload_items = [dict(x) for x in stored_resolved]
            # Preserve user edits made to qty/unit/slot/name in ConfirmCard
            if len(meal_payload_items) == len(p.meal_items):
                for resolved_entry, edited_item in zip(meal_payload_items, p.meal_items):
                    resolved_entry["qty"] = edited_item.qty
                    resolved_entry["unit"] = edited_item.unit
                    resolved_entry["slot"] = edited_item.slot
                    if edited_item.name_as_said != resolved_entry.get("name_as_said"):
                        resolved_entry["name_as_said"] = edited_item.name_as_said
                        resolved_entry["food_id"] = None
                        resolved_entry["food_name"] = None
                        resolved_entry["status"] = "unresolved"
                        resolved_entry["confidence"] = 0.0
            else:
                meal_payload_items = [m.model_dump() for m in p.meal_items]
        else:
            meal_payload_items = [m.model_dump() for m in p.meal_items]
        ev = append_event(
            db,
            user_id=user.id,
            event_type="meal_logged",
            payload={"items": meal_payload_items, "raw_text": interp.raw_text},
            provenance="user_stated",
        )
        created_ids.append(ev.id)

    for c in p.constraints:
        if c.value is not None:
            ev = append_event(
                db,
                user_id=user.id,
                event_type="constraint_set",
                payload=c.model_dump(),
                provenance="user_stated",
            )
            created_ids.append(ev.id)

    has_readiness = (
        p.readiness.sleep_hours is not None
        or p.readiness.fatigue is not None
        or bool(p.readiness.soreness)
        or bool(p.readiness.pain)
    )
    if has_readiness:
        ev = append_event(
            db,
            user_id=user.id,
            event_type="readiness_reported",
            payload=p.readiness.model_dump(),
            provenance="user_stated",
        )
        created_ids.append(ev.id)

    for pain_item in p.readiness.pain:
        ev = append_event(
            db,
            user_id=user.id,
            event_type="safety_flag_raised",
            payload={"region": pain_item.region, "source": "user_confirmation"},
            provenance="user_stated",
        )
        created_ids.append(ev.id)

    if p.workout_reference.muscle or p.workout_reference.when:
        ev = append_event(
            db,
            user_id=user.id,
            event_type="workout_logged",
            payload=p.workout_reference.model_dump(),
            provenance="user_stated",
        )
        created_ids.append(ev.id)

    interp.status = "confirmed"
    interp.resolved_json = json.dumps(p.model_dump(), ensure_ascii=False)
    db.flush()

    plan_bundle = _persist_new_plan(db, user.id)
    snapshot = build_snapshot(db, user.id)
    events = list_user_events(db, user.id)
    return {
        "confirmed": True,
        "interpretation_id": interp.id,
        "events_created": created_ids,
        "snapshot_hash": snapshot.snapshot_hash,
        "snapshot": snapshot.model_dump(),
        "events": events,
        "plan_bundle": plan_bundle,
    }


# --- Day 2: Nutrition & Food Search Routes ---

@router.get("/foods/search")
def foods_search(
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=12, ge=1, le=50),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    total = int(db.scalar(select(func.count(Food.id))) or 0)
    items = search_foods(db, q, limit=limit)
    uid: str | None = None
    token = _extract_session_token(authorization, ripple_session)
    if token is not None:
        uid = _verify_session_token(token)
    elif not settings.is_production:
        uid = (x_user_id or DEMO_USER_ID).strip()
    if uid:
        overrides = _user_price_override_map(db, uid)
        if overrides:
            for item in items:
                fid = item.get("food_id") or item.get("id")
                if fid in overrides:
                    item["approx_price_inr"] = overrides[fid]
                    item["price_source"] = "user_override"
    return {"query": q, "total": total, "items": items}


@router.patch("/foods/{food_id}/price")
def update_food_price(
    food_id: str,
    body: FoodPriceUpdateRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    food = db.get(Food, food_id)
    if food is None:
        raise HTTPException(status_code=404, detail=f"Food not found: {food_id}")
    new_price = round(float(body.approx_price_inr), 1)
    override = db.scalar(
        select(UserFoodPriceOverride).where(
            UserFoodPriceOverride.user_id == user.id,
            UserFoodPriceOverride.food_id == food_id,
        )
    )
    if override is None:
        override = UserFoodPriceOverride(
            user_id=user.id,
            food_id=food_id,
            approx_price_inr=new_price,
            updated_at=datetime.now(timezone.utc),
        )
        db.add(override)
    else:
        override.approx_price_inr = new_price
        override.updated_at = datetime.now(timezone.utc)
    db.flush()
    plan_bundle = _persist_new_plan(db, user.id)
    return {
        "food_id": food.id,
        "name": food.name,
        "approx_price_inr": override.approx_price_inr,
        "price_source": "user_override",
        "plan_bundle": plan_bundle,
    }


@router.post("/meals")
def log_meal(
    body: MealLogRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    target_date = _validate_iso_date(body.date) if body.date else _utc_today_iso()
    resolved_items: list[dict[str, Any]] = []
    for item in body.items:
        food = db.get(Food, item.food_id)
        if food is None:
            raise HTTPException(status_code=404, detail=f"Food not found: {item.food_id}")
        resolved_items.append(
            {
                "name_as_said": food.name.lower(),
                "food_id": food.id,
                "food_name": food.name,
                "qty": item.qty,
                "unit": item.unit or food.serving_unit,
                "slot": body.slot,
                "status": "resolved",
            }
        )
    ev = append_event(
        db,
        user_id=user.id,
        event_type="meal_logged",
        payload={"slot": body.slot, "items": resolved_items},
        provenance="user_stated",
        occurred_at=f"{target_date}T12:00:00+00:00",
    )
    db.commit()
    return {"event_id": ev.id, "nutrition_day": calculate_day_nutrition(db, user.id, target_date)}


@router.post("/day/complete")
def mark_day_complete(
    body: DayCompleteRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    norm_date = _validate_iso_date(body.date)
    ds = db.get(DayStatus, (user.id, norm_date))
    if ds is None:
        ds = DayStatus(user_id=user.id, date=norm_date, is_complete=body.is_complete, marked_by="user")
        db.add(ds)
    else:
        ds.is_complete = body.is_complete
        ds.marked_by = "user"
    db.commit()
    return {"date": norm_date, "is_complete": body.is_complete}


@router.get("/nutrition/day")
def get_nutrition_day(
    target_date: str | None = Query(default=None, alias="date"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    d_str = _validate_iso_date(target_date) if target_date else _utc_today_iso()
    return calculate_day_nutrition(db, user.id, d_str)


@router.get("/nutrition/assessment")
def get_nutrition_assessment(
    days: int = Query(default=7, ge=1, le=30),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    return assess_nutrition_window(db, user.id, days=days)


# --- Day 3: Exercise, Readiness & Ripple Planner Routes ---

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
    return {
        "plan_id": latest.id,
        "snapshot_hash": latest.snapshot_hash,
        "rules_version": latest.rules_version,
        "is_stale": latest.snapshot_hash != current_snapshot.snapshot_hash,
        "plan": json.loads(latest.plan_json),
        "previous_plan": json.loads(prev.plan_json) if prev else None,
        "diff": json.loads(latest.diff_json),
        "trace": json.loads(latest.trace_json),
    }


@router.post("/plan/replan")
def replan_today(
    body: ReplanRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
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
    if body.budget_inr is not None:
        append_event(
            db,
            user_id=user.id,
            event_type="constraint_set",
            payload={"type": "budget_inr", "value": body.budget_inr, "scope": "today", "applies_to": "dinner"},
            provenance="user_stated",
        )
    db.flush()
    return _persist_new_plan(db, user.id, missed_workout=body.missed_workout)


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

@router.get("/progress/week")
def get_progress_week(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id, authorization, ripple_session)
    nutr = assess_nutrition_window(db, user.id, days=7)
    sets_logged = int(
        db.scalar(
            select(func.count(Event.id)).where(
                Event.user_id == user.id,
                Event.event_type == "workout_logged",
            )
        )
        or 0
    )
    plans_count = int(
        db.scalar(select(func.count(Plan.id)).where(Plan.user_id == user.id)) or 0
    )
    fb_rows = db.execute(
        select(RecommendationFeedback.action, func.count(RecommendationFeedback.id))
        .where(RecommendationFeedback.user_id == user.id)
        .group_by(RecommendationFeedback.action)
    ).all()
    fb_counts = {action: int(cnt) for action, cnt in fb_rows}
    accepted = fb_counts.get("accept", 0)
    rejected = fb_counts.get("reject", 0)
    total_fb = sum(fb_counts.values())
    return {
        "complete_food_days": nutr["complete_days"],
        "window_days": nutr["days"],
        "sets_logged": sets_logged,
        "plans_generated": plans_count,
        "feedback_summary": {"accept": accepted, "reject": rejected, "total": total_fb},
        "day_completeness": nutr["day_completeness"],
    }


@router.post("/tts")
async def text_to_speech(
    body: TTSRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    _require_consent(profile)
    lang = normalize_language_code(body.language_code or profile.preferred_language)
    text_to_speak = body.text
    was_translated = False
    if body.translate and lang != "en-IN":
        try:
            text_to_speak, was_translated = await translate_text(
                body.text, source_language_code="en-IN", target_language_code=lang
            )
        except SarvamError:
            text_to_speak, was_translated = body.text, False
    try:
        res = await synthesize_speech_cached(
            db,
            text_to_speak,
            speaker=body.speaker,
            language_code=lang,
            pace=body.pace,
        )
        res["language_code"] = lang
        res["translated"] = was_translated
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SarvamQuotaError as exc:
        raise HTTPException(status_code=402, detail="Voice synthesis quota exhausted.") from exc
    except SarvamRequestError as exc:
        raise HTTPException(status_code=400, detail="Invalid voice synthesis request.") from exc
    except (SarvamRateLimitError, SarvamUnavailableError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="Voice synthesis is temporarily unavailable.") from exc


# --- Extended Sarvam Suite: Dictate, Document AI, Prism, Token Factory ---

class PrismTriageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=1500)


class ProgressRecapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language_code: str | None = Field(default=None, max_length=16)


async def _read_upload_bounded(upload: UploadFile, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(AUDIO_READ_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds 10 MB limit.")
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/voice/dictate")
async def voice_dictate(
    file: UploadFile = File(...),
    language_code: str = Form("ta-IN"),
    context_text: str | None = Form(None),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    _require_consent(profile)
    audio_bytes = await _read_upload_bounded(file, settings.max_audio_bytes)
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio upload.")
    raw_mime = (file.content_type or "audio/webm").split(";", 1)[0].strip().lower()
    if raw_mime not in ALLOWED_AUDIO_MIME_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported audio type: {raw_mime}")
    safe_name = _sanitize_upload_filename(file.filename)
    try:
        return await dictate_audio(
            audio_bytes,
            filename=safe_name,
            content_type=raw_mime,
            language_code=normalize_language_code(language_code or profile.preferred_language),
            context_text=context_text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SarvamQuotaError as exc:
        raise HTTPException(status_code=402, detail={"message": str(exc), "fallback": "manual"}) from exc
    except (SarvamRateLimitError, SarvamUnavailableError, SarvamRequestError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail={"message": str(exc), "fallback": "manual"}) from exc


@router.post("/triage/prism")
async def prism_triage(
    body: PrismTriageRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    if settings.sarvam_mode() != "live" or not profile.consent_sarvam_at:
        return deterministic_triage_fallback(body.text)
    try:
        return await triage_input_with_prism(body.text)
    except (SarvamError, RuntimeError):
        return deterministic_triage_fallback(body.text)


@router.post("/document/parse")
async def parse_document(
    file: UploadFile = File(...),
    language_code: str = Form("en-IN"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Parse hostel mess menu / nutrition label via Document AI → pending Interpretation for ConfirmCard."""
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    _require_consent(profile)
    doc_bytes = await _read_upload_bounded(file, settings.max_audio_bytes)
    if not doc_bytes:
        raise HTTPException(status_code=400, detail="Uploaded document is empty.")
    raw_mime = (file.content_type or "application/octet-stream").split(";", 1)[0].strip().lower()
    if raw_mime not in ALLOWED_DOC_MIME_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported document type ({raw_mime}). Upload PDF, PNG, JPG, or WEBP.",
        )
    safe_name = _sanitize_upload_filename(file.filename)
    try:
        doc_res = await parse_document_with_sarvam(
            doc_bytes,
            filename=safe_name,
            content_type=raw_mime,
            language_code=normalize_language_code(language_code),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SarvamQuotaError as exc:
        raise HTTPException(status_code=402, detail={"message": str(exc), "fallback": "manual"}) from exc
    except (SarvamError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail={"message": str(exc), "fallback": "manual"}) from exc

    extracted_text = doc_res["text"][:2000]
    try:
        ext = await extract_proposal(extracted_text)
    except SarvamQuotaError as exc:
        raise HTTPException(
            status_code=402,
            detail={"message": "Sarvam quota exhausted during meal extraction.", "fallback": "manual"},
        ) from exc
    except (SarvamError, RuntimeError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"message": "Could not extract meal items right now.", "fallback": "manual"},
        ) from exc
    if not ext["ok"] or ext["proposal"] is None:
        return {
            "status": "parsed_only",
            "document_job_id": doc_res["job_id"],
            "raw_text": extracted_text,
            "error": ext.get("error"),
            "fallback": "manual",
        }
    proposal: RippleExtractionProposal = ext["proposal"]
    resolved = await resolve_meal_items(db, [m.model_dump() for m in proposal.meal_items])
    interp = Interpretation(
        id=f"int_{uuid.uuid4().hex[:16]}",
        user_id=user.id,
        raw_text=extracted_text,
        proposal_json=json.dumps(proposal.model_dump(), ensure_ascii=False),
        resolved_json=json.dumps({"meal_items": resolved}, ensure_ascii=False),
        status="pending",
        latency_ms=ext["latency_ms"],
        created_at=utc_now_iso(),
    )
    db.add(interp)
    db.commit()
    return {
        "interpretation_id": interp.id,
        "status": "pending",
        "document_job_id": doc_res["job_id"],
        "raw_text": extracted_text,
        "proposal": proposal.model_dump(),
        "resolved_meals": resolved,
        "needs_clarification": proposal.needs_clarification,
        "latency_ms": ext["latency_ms"],
        "attempts": ext.get("attempts", 1),
    }


@router.post("/progress/recap")
async def progress_weekly_recap(
    body: ProgressRecapRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Generate a grounded 2-sentence weekly recap via Sarvam Token Factory (+ optional translation)."""
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    nutr = assess_nutrition_window(db, user.id, days=7)
    sets_logged = int(
        db.scalar(
            select(func.count(Event.id)).where(
                Event.user_id == user.id,
                Event.event_type == "workout_logged",
            )
        )
        or 0
    )
    plans_count = int(db.scalar(select(func.count(Plan.id)).where(Plan.user_id == user.id)) or 0)
    fb_rows = db.execute(
        select(RecommendationFeedback.action, func.count(RecommendationFeedback.id))
        .where(RecommendationFeedback.user_id == user.id)
        .group_by(RecommendationFeedback.action)
    ).all()
    fb_counts = {action: int(cnt) for action, cnt in fb_rows}
    stats = {
        "complete_food_days": nutr["complete_days"],
        "window_days": nutr["days"],
        "sets_logged": sets_logged,
        "plans_generated": plans_count,
        "feedback_accept": fb_counts.get("accept", 0),
        "feedback_reject": fb_counts.get("reject", 0),
    }
    lang = normalize_language_code(body.language_code or profile.preferred_language)
    if settings.sarvam_mode() != "live" or not profile.consent_sarvam_at:
        return {
            "recap": deterministic_weekly_recap(stats),
            "model": "deterministic",
            "source": "deterministic_fallback",
            "language_code": lang,
            "translated": False,
            "latency_ms": 0.0,
            "stats": stats,
        }
    try:
        res = await generate_weekly_recap(stats)
    except (SarvamError, RuntimeError):
        res = {
            "recap": deterministic_weekly_recap(stats),
            "model": "deterministic",
            "source": "deterministic_fallback",
            "latency_ms": 0.0,
        }
    recap_text = res["recap"]
    was_translated = False
    if lang != "en-IN":
        try:
            recap_text, was_translated = await translate_text(
                recap_text, source_language_code="en-IN", target_language_code=lang
            )
        except (SarvamError, RuntimeError):
            was_translated = False
    res["recap"] = recap_text
    res["language_code"] = lang
    res["translated"] = was_translated
    res["stats"] = stats
    return res


# --- Check-In Call Voice Agent (In-App Turn State Machine -> Pending Interpretation) ---

class CheckInTurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    step: CheckInStep = "readiness"
    user_text: str | None = Field(default=None, max_length=800)
    language_code: str | None = Field(default=None, max_length=16)


class CheckInCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turns: list[str] = Field(min_length=1, max_length=10)


@router.post("/checkin/turn")
async def checkin_call_turn(
    body: CheckInTurnRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Advance the 3-turn check-in call state machine (never mutates DB state)."""
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    _check_rate_limit("checkin_turn", f"{user.id}:{_client_ip(request)}", max_requests=30, window_seconds=60.0)
    lang = normalize_language_code(body.language_code or profile.preferred_language)
    return await run_checkin_turn(
        body.step,
        body.user_text,
        language_code=lang,
        has_consent=bool(profile.consent_sarvam_at),
    )


@router.post("/checkin/complete")
async def checkin_call_complete(
    body: CheckInCompleteRequest,
    request: Request,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    ripple_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Extract structured proposal from the check-in call transcript into a pending Interpretation.

    Strictly preserves RIPPLE's invariant: NEVER mutates Plan or Event before user confirmation.
    """
    user, profile = _require_user(db, x_user_id, authorization, ripple_session)
    _check_rate_limit("checkin_complete", f"{user.id}:{_client_ip(request)}", max_requests=10, window_seconds=60.0)
    _require_consent(profile)
    combined = combine_checkin_transcript(body.turns)
    if not combined:
        raise HTTPException(status_code=400, detail="Check-in call transcript is empty.")

    try:
        result = await extract_proposal(combined)
    except SarvamQuotaError as exc:
        raise HTTPException(
            status_code=402,
            detail={"message": "Sarvam credits exhausted. Please enter updates manually.", "fallback": "manual"},
        ) from exc
    except (SarvamRateLimitError, SarvamUnavailableError, SarvamRequestError, RuntimeError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"message": "Could not extract check-in call details right now.", "fallback": "manual"},
        ) from exc

    interp_id = f"int_{uuid.uuid4().hex[:16]}"
    if not result["ok"] or result["proposal"] is None:
        row = Interpretation(
            id=interp_id,
            user_id=user.id,
            raw_text=combined,
            proposal_json="{}",
            resolved_json="{}",
            status="failed",
            latency_ms=result["latency_ms"],
            created_at=utc_now_iso(),
        )
        db.add(row)
        db.commit()
        return {
            "interpretation_id": interp_id,
            "status": "failed",
            "fallback": "manual",
            "error": result.get("error"),
            "raw_text": combined,
            "latency_ms": result["latency_ms"],
        }

    proposal: RippleExtractionProposal = result["proposal"]
    proposal_dict = proposal.model_dump()
    resolved_meals = await resolve_meal_items(db, proposal_dict.get("meal_items", []))
    row = Interpretation(
        id=interp_id,
        user_id=user.id,
        raw_text=combined,
        proposal_json=json.dumps(proposal_dict, ensure_ascii=False),
        resolved_json=json.dumps({"meal_items": resolved_meals}, ensure_ascii=False),
        status="pending",
        latency_ms=result["latency_ms"],
        created_at=utc_now_iso(),
    )
    db.add(row)
    db.commit()
    return {
        "interpretation_id": interp_id,
        "status": "pending",
        "raw_text": combined,
        "proposal": proposal_dict,
        "resolved_meals": resolved_meals,
        "needs_clarification": proposal.needs_clarification,
        "latency_ms": result["latency_ms"],
        "attempts": result.get("attempts", 1),
    }
