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
from collections import OrderedDict, deque
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Cookie, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.context.events import append_event, list_user_events, to_local_date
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
    SarvamAuthError,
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



class ConsentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accepted: bool


class InterpretRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=2000)


class SimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    time_min: int | None = Field(default=None, ge=10, le=120)
    budget_inr: float | None = Field(default=None, ge=20, le=500)
    gym_ok: bool | None = None
    sleep_hours: float | None = Field(default=None, ge=0.0, le=16.0)
    diet_type: Literal["veg", "vegan", "vegetarian", "eggetarian", "non_veg"] | None = None
    kitchen_mode: Literal["full", "kettle", "none"] | None = None
    no_fridge: bool | None = None

    @model_validator(mode="after")
    def _normalize_diet_type(self) -> SimulateRequest:
        if self.diet_type == "veg":
            self.diet_type = "vegetarian"
        return self


class MemoryClearRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["standing_default", "dismissed_promotion", "preferred_exercise"]
    key: str = Field(min_length=1, max_length=120)


class SafetyFlagRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    region: str = Field(min_length=2, max_length=64)


class BodyMetricsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    age: int = Field(ge=14, le=100)
    height_cm: float = Field(ge=100.0, le=250.0)
    weight_kg: float = Field(ge=30.0, le=250.0)
    goal: Literal["muscle_gain", "fat_loss", "maintenance", "general_fitness"] | None = None


SESSION_COOKIE_NAME = "ripple_session"
_RATE_LIMIT_LOCK = threading.Lock()
_RATE_LIMIT_BUCKETS: OrderedDict[str, deque[float]] = OrderedDict()
_RATE_LIMIT_WINDOWS: dict[str, float] = {}
_RATE_LIMIT_LAST_PRUNE = 0.0
_RATE_LIMIT_PRUNE_INTERVAL = 60.0
_RATE_LIMIT_PRUNE_THRESHOLD = 1024
_RATE_LIMIT_MAX_KEYS = 4096
_SCRYPT_SEMAPHORE = threading.Semaphore(4)
_DUMMY_SCRYPT_HASH = f"scrypt${'0' * 32}${'0' * 64}"


def _check_rate_limit(bucket: str, key: str, max_requests: int, window_seconds: float) -> None:
    global _RATE_LIMIT_LAST_PRUNE
    now = time.monotonic()
    cutoff = now - window_seconds
    full_key = f"{bucket}:{key}"
    with _RATE_LIMIT_LOCK:
        if (
            now - _RATE_LIMIT_LAST_PRUNE >= _RATE_LIMIT_PRUNE_INTERVAL
            or len(_RATE_LIMIT_BUCKETS) > _RATE_LIMIT_PRUNE_THRESHOLD
        ):
            empty_keys: list[str] = []
            for k, bucket_dq in _RATE_LIMIT_BUCKETS.items():
                k_cutoff = now - _RATE_LIMIT_WINDOWS.get(k, window_seconds)
                while bucket_dq and bucket_dq[0] < k_cutoff:
                    bucket_dq.popleft()
                if not bucket_dq:
                    empty_keys.append(k)
            for k in empty_keys:
                _RATE_LIMIT_BUCKETS.pop(k, None)
                _RATE_LIMIT_WINDOWS.pop(k, None)
            _RATE_LIMIT_LAST_PRUNE = now

        dq = _RATE_LIMIT_BUCKETS.get(full_key)
        if dq is None:
            while len(_RATE_LIMIT_BUCKETS) >= _RATE_LIMIT_MAX_KEYS:
                oldest_key, _ = _RATE_LIMIT_BUCKETS.popitem(last=False)
                _RATE_LIMIT_WINDOWS.pop(oldest_key, None)
            dq = deque()
            _RATE_LIMIT_BUCKETS[full_key] = dq
        else:
            _RATE_LIMIT_BUCKETS.move_to_end(full_key)
        _RATE_LIMIT_WINDOWS[full_key] = window_seconds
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
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            return parts[-1]
    return "unknown"
AUDIO_READ_CHUNK_BYTES = 65536  # 64 KB
ALLOWED_AUDIO_MIME_TYPES = {
    "audio/webm",
    "audio/mp4",
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/ogg",
    "audio/flac",
    "audio/m4a",
    "audio/x-m4a",
    "audio/aac",
    "audio/opus",
    "video/webm",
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
    needs_clarification: bool | None = None
    clarification_note: str | None = Field(default=None, max_length=300)


from app.interpret.nutrition_label import NutritionLabelProposal


class ConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    edited_proposal: RippleExtractionProposal
    resolved_meals: list[ResolvedMealItemRequest] | None = Field(default=None, max_length=30)
    nutrition_label: NutritionLabelProposal | None = None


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


class ReadinessSorenessItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    region: str = Field(min_length=1, max_length=64)
    level: int | None = Field(default=None, ge=0, le=5)
    severity: int | None = Field(default=None, ge=0, le=10)


class ReadinessPainItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    region: str = Field(min_length=1, max_length=64)
    level: int | None = Field(default=None, ge=0, le=5)
    severity: int | None = Field(default=None, ge=0, le=10)


class ReadinessInputRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    fatigue: int | None = Field(default=None, ge=0, le=10)
    soreness: list[ReadinessSorenessItem] = Field(default_factory=list, max_length=15)
    pain: list[ReadinessPainItem] = Field(default_factory=list, max_length=15)


class ReplanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gym_ok: bool | None = None
    time_min: int | None = Field(default=None, ge=10, le=180)
    budget_inr: float | None = Field(default=None, ge=10, le=5000)
    daily_budget_inr: float | None = Field(default=None, ge=60, le=5000)
    missed_workout: bool = False


class SetLogRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    exercise_id: str = Field(min_length=1, max_length=64)
    set_num: int = Field(default=1, ge=1, le=10)
    reps: int | None = Field(default=None, ge=1, le=100)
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
    type: Literal["time_min", "budget_inr", "gym_ok"]
    value: int | float | bool
    action: str = Field(pattern="^(accept|dismiss)$")

    @model_validator(mode="after")
    def _validate_value_for_type(self) -> ConstraintPromotionRequest:
        if self.type == "time_min":
            if isinstance(self.value, bool) or not isinstance(self.value, (int, float)):
                raise ValueError("time_min must be an integer between 10 and 180")
            if not math.isfinite(float(self.value)):
                raise ValueError("time_min must be an integer between 10 and 180")
            if isinstance(self.value, float) and not self.value.is_integer():
                raise ValueError("time_min must be an integer between 10 and 180")
            iv = int(self.value)
            if not (10 <= iv <= 180):
                raise ValueError("time_min must be between 10 and 180")
            self.value = iv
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
    password: str = Field(min_length=8, max_length=128)
    label: str = Field(default="", max_length=80)
    preferred_language: str = Field(default="ta-IN", max_length=16)
    goal: Literal["muscle_gain", "fat_loss", "maintenance", "general_fitness"] = "muscle_gain"
    experience_level: str = Field(default="beginner", pattern="^(beginner|intermediate)$")
    age: int | None = Field(default=None, ge=13, le=100)
    height_cm: float | None = Field(default=None, ge=100.0, le=250.0)
    weight_kg: float | None = Field(default=None, ge=25.0, le=300.0)
    diet_type: str = Field(default="eggetarian", pattern="^(veg|vegan|vegetarian|eggetarian|non_veg)$")
    allergens: list[str] = Field(default_factory=list, max_length=10)
    dinner_budget_inr: float = Field(default=120.0, ge=20.0, le=5000.0)
    gym_ok: bool = True
    equipment: list[str] = Field(default_factory=lambda: ["gym_full"], max_length=3)
    time_min: int = Field(default=45, ge=10, le=180)
    pain_regions: list[str] = Field(default_factory=list, max_length=8)
    consent_sarvam: bool = False

    @model_validator(mode="after")
    def _normalize_diet_type(self) -> AuthRegisterRequest:
        if self.diet_type == "veg":
            self.diet_type = "vegetarian"
        return self


class OnboardingParseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=1200)
    preferred_language: str | None = Field(default=None, max_length=16)


class LanguageUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preferred_language: str = Field(min_length=2, max_length=16)


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    label: str | None = Field(default=None, min_length=1, max_length=80)
    age: int | None = Field(default=None, ge=14, le=100)
    height_cm: float | None = Field(default=None, ge=100.0, le=250.0)
    weight_kg: float | None = Field(default=None, ge=30.0, le=250.0)
    goal: Literal["muscle_gain", "fat_loss", "maintenance", "general_fitness"] | None = None
    experience_level: Literal["beginner", "intermediate"] | None = None
    diet_type: Literal["veg", "vegetarian", "vegan", "eggetarian", "non_veg"] | None = None
    allergens: list[str] | None = Field(default=None, max_length=15)
    preferred_language: str | None = Field(default=None, min_length=2, max_length=16)
    time_min: int | None = Field(default=None, ge=10, le=120)
    dinner_budget_inr: float | None = Field(default=None, ge=0.0, le=5000.0)
    gym_ok: bool | None = None
    equipment: list[Literal["bodyweight", "dumbbells", "gym_full"]] | None = Field(
        default=None, min_length=1, max_length=6
    )
    kitchen_mode: Literal["full", "kettle", "none"] | None = None
    no_fridge: bool | None = None

    @model_validator(mode="after")
    def _normalize_fields(self) -> "ProfileUpdateRequest":
        if self.diet_type == "veg":
            self.diet_type = "vegetarian"
        if self.label is not None:
            stripped = self.label.strip()
            if not stripped:
                raise ValueError("label cannot be blank.")
            self.label = stripped
        if self.allergens is not None:
            cleaned: list[str] = []
            seen: set[str] = set()
            for raw in self.allergens:
                val = str(raw).strip().lower()
                if not val:
                    continue
                if len(val) > 32:
                    raise ValueError("Each allergen must be at most 32 characters.")
                if val not in seen:
                    seen.add(val)
                    cleaned.append(val)
            self.allergens = cleaned
        if self.preferred_language is not None:
            self.preferred_language = normalize_language_code(self.preferred_language)
        if self.equipment is not None:
            deduped: list[Literal["bodyweight", "dumbbells", "gym_full"]] = []
            for eq in self.equipment:
                if eq not in deduped:
                    deduped.append(eq)
            self.equipment = deduped
        return self


class SafetyClearRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    region: str | None = Field(default=None, max_length=40)


def _hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    with _SCRYPT_SEMAPHORE:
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
    try:
        with _SCRYPT_SEMAPHORE:
            derived = hashlib.scrypt(
                password.encode("utf-8"), salt=salt.encode("utf-8"), n=16384, r=8, p=1, dklen=32
            ).hex()
    except ValueError:
        return False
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
    if not user_id or not (exp_str.isascii() and exp_str.isdigit()) or not supplied_sig:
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


def _persist_new_plan(
    db: Session, user_id: str, *, missed_workout: bool = False, commit: bool = True
) -> dict[str, Any]:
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
        date=to_local_date(datetime.now(timezone.utc)).isoformat(),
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
    if commit:
        db.commit()
    else:
        db.flush()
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
        requested = (user_id or DEMO_USER_ID).strip()
        if requested != DEMO_USER_ID:
            raise HTTPException(
                status_code=401,
                detail="Authentication required for non-demo accounts.",
            )
        uid = DEMO_USER_ID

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
            mb = max_bytes / (1024 * 1024)
            limit_label = f"{int(mb)} MB" if mb.is_integer() else f"{mb:.1f} MB"
            raise HTTPException(status_code=413, detail=f"Uploaded file exceeds {limit_label} limit.")
        chunks.append(chunk)
    return b"".join(chunks)



