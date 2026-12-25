from __future__ import annotations

import json
import uuid
from typing import Any

from datetime import date
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.context.events import append_event, list_user_events
from app.context.promotions import _promo_key, detect_standing_promotions
from app.context.snapshot import build_snapshot
from app.core.config import settings
from app.db.models import DayStatus, Event, Exercise, Food, Interpretation, Plan, Profile, RecommendationFeedback, User
from app.db.seed import DEMO_USER_ID, ensure_demo_user, utc_now_iso
from app.db.session import get_db
from app.interpret.extraction import extract_proposal
from app.interpret.food_resolver import resolve_meal_items, search_foods
from app.interpret.schemas import RippleExtractionProposal
from app.nutrition.assessment import assess_nutrition_window
from app.nutrition.calculator import calculate_day_nutrition
from app.planner.ripple import plan_day
from app.sarvam.client import (
    SarvamQuotaError,
    SarvamRateLimitError,
    SarvamRequestError,
    SarvamUnavailableError,
)
from app.sarvam.stt import transcribe_audio
from app.sarvam.tts import synthesize_speech_cached

router = APIRouter(prefix="/api")


class ConsentRequest(BaseModel):
    accepted: bool


class InterpretRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class ConfirmRequest(BaseModel):
    edited_proposal: RippleExtractionProposal
    resolved_meals: list[dict[str, Any]] | None = None


class MealLogItemRequest(BaseModel):
    food_id: str
    qty: float = Field(gt=0, le=50)
    unit: str | None = None


class MealLogRequest(BaseModel):
    slot: str = "snack"
    items: list[MealLogItemRequest] = Field(min_length=1)
    date: str | None = None


class DayCompleteRequest(BaseModel):
    date: str
    is_complete: bool


class ReadinessInputRequest(BaseModel):
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    fatigue: int | None = Field(default=None, ge=0, le=10)
    soreness: list[dict[str, Any]] = Field(default_factory=list)
    pain: list[dict[str, Any]] = Field(default_factory=list)


class ReplanRequest(BaseModel):
    gym_ok: bool | None = None
    time_min: int | None = Field(default=None, ge=10, le=180)
    budget_inr: float | None = Field(default=None, ge=10, le=5000)
    missed_workout: bool = False


class SetLogRequest(BaseModel):
    exercise_id: str
    set_num: int = Field(ge=1, le=10)
    reps: int = Field(ge=1, le=100)
    weight_kg: float | None = Field(default=None, ge=0, le=500)
    rir: int | None = Field(default=None, ge=0, le=10)
    completed: bool = True


class FeedbackRequest(BaseModel):
    plan_id: str
    target_type: str
    target_id: str
    action: str
    reason: str | None = None


class ExercisePreferencesRequest(BaseModel):
    preferred_exercises: list[str] = Field(default_factory=list)


class ConstraintPromotionRequest(BaseModel):
    type: str
    value: int | float | bool
    action: str = Field(pattern="^(accept|dismiss)$")


class FoodPriceUpdateRequest(BaseModel):
    approx_price_inr: float = Field(gt=0, le=5000)


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    language_code: str = "ta-IN"
    speaker: str = "ratan"
    pace: float = Field(default=1.0, ge=0.5, le=2.0)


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
        date=date.today().isoformat(),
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


def _require_user(db: Session, user_id: str | None) -> tuple[User, Profile]:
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
def start_demo_session(db: Session = Depends(get_db)) -> dict[str, Any]:
    user, profile = ensure_demo_user(db)
    snapshot = build_snapshot(db, user.id)
    events = list_user_events(db, user.id)
    return {
        "user_id": user.id,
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
            "standing_constraints": json.loads(profile.standing_constraints_json or "{}"),
            "consent_sarvam_at": profile.consent_sarvam_at,
        },
        "snapshot_hash": snapshot.snapshot_hash,
        "snapshot": snapshot.model_dump(),
        "events": events,
    }


@router.get("/me/profile")
def get_profile(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id)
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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _user, profile = _require_user(db, x_user_id)
    profile.consent_sarvam_at = utc_now_iso() if body.accepted else None
    db.commit()
    return {"accepted": body.accepted, "consent_sarvam_at": profile.consent_sarvam_at}


@router.delete("/me")
def delete_me(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
    db.delete(user)
    db.commit()
    return {"deleted": True, "user_id": user.id}


@router.post("/voice/transcribe")
async def voice_transcribe(
    file: UploadFile = File(...),
    language_code: str = Form(default="unknown"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _user, profile = _require_user(db, x_user_id)
    _require_consent(profile)

    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is empty.")
    if len(audio_bytes) > settings.max_audio_bytes:
        raise HTTPException(status_code=413, detail="Audio file exceeds 10 MB limit.")

    content_type = (file.content_type or "audio/webm").split(";")[0].strip()
    filename = file.filename or "recording.webm"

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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id)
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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
    interp = db.get(Interpretation, interpretation_id)
    if interp is None or interp.user_id != user.id:
        raise HTTPException(status_code=404, detail="Interpretation not found.")
    if interp.status == "confirmed":
        raise HTTPException(status_code=409, detail="Interpretation already confirmed.")
    if interp.status == "failed":
        raise HTTPException(status_code=400, detail="Cannot confirm a failed interpretation.")

    p = body.edited_proposal
    created_ids: list[str] = []

    if p.meal_items:
        stored_resolved = json.loads(interp.resolved_json or "{}").get("meal_items", [])
        if body.resolved_meals is not None:
            meal_payload_items = list(body.resolved_meals)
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
    db.commit()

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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    total = db.query(Food).count()
    return {"query": q, "total": total, "items": search_foods(db, q, limit=limit)}


@router.patch("/foods/{food_id}/price")
def update_food_price(
    food_id: str,
    body: FoodPriceUpdateRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    food = db.get(Food, food_id)
    if food is None:
        raise HTTPException(status_code=404, detail=f"Food not found: {food_id}")
    food.approx_price_inr = round(float(body.approx_price_inr), 1)
    food.price_source = "user_override"
    db.commit()
    plan_bundle = None
    uid = (x_user_id or DEMO_USER_ID).strip()
    if db.get(User, uid) is not None and db.get(Profile, uid) is not None:
        plan_bundle = _persist_new_plan(db, uid)
    return {
        "food_id": food.id,
        "name": food.name,
        "approx_price_inr": food.approx_price_inr,
        "price_source": food.price_source,
        "plan_bundle": plan_bundle,
    }


@router.post("/meals")
def log_meal(
    body: MealLogRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
    target_date = _validate_iso_date(body.date) if body.date else date.today().isoformat()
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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
    _validate_iso_date(body.date)
    ds = db.get(DayStatus, (user.id, body.date))
    if ds is None:
        ds = DayStatus(user_id=user.id, date=body.date, is_complete=body.is_complete, marked_by="user")
        db.add(ds)
    else:
        ds.is_complete = body.is_complete
        ds.marked_by = "user"
    db.commit()
    return {"date": body.date, "is_complete": body.is_complete}


@router.get("/nutrition/day")
def get_nutrition_day(
    target_date: str | None = Query(default=None, alias="date"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
    d_str = _validate_iso_date(target_date) if target_date else date.today().isoformat()
    return calculate_day_nutrition(db, user.id, d_str)


@router.get("/nutrition/assessment")
def get_nutrition_assessment(
    days: int = Query(default=7, ge=1, le=30),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
    return assess_nutrition_window(db, user.id, days=days)


# --- Day 3: Exercise, Readiness & Ripple Planner Routes ---

@router.post("/readiness")
def report_readiness(
    body: ReadinessInputRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
    ev = append_event(
        db,
        user_id=user.id,
        event_type="readiness_reported",
        payload=body.model_dump(),
        provenance="user_stated",
    )
    for pain_item in body.pain:
        if pain_item.get("region"):
            append_event(
                db,
                user_id=user.id,
                event_type="safety_flag_raised",
                payload={"region": pain_item["region"]},
                provenance="user_stated",
            )
    db.commit()
    return {"event_id": ev.id, **_persist_new_plan(db, user.id)}


@router.get("/plan/today")
def get_plan_today(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
    latest = db.scalars(
        select(Plan).where(Plan.user_id == user.id).order_by(Plan.created_at.desc()).limit(1)
    ).first()
    if latest is None:
        return _persist_new_plan(db, user.id)
    prev = db.get(Plan, latest.previous_plan_id) if latest.previous_plan_id else None
    return {
        "plan_id": latest.id,
        "snapshot_hash": latest.snapshot_hash,
        "rules_version": latest.rules_version,
        "plan": json.loads(latest.plan_json),
        "previous_plan": json.loads(prev.plan_json) if prev else None,
        "diff": json.loads(latest.diff_json),
        "trace": json.loads(latest.trace_json),
    }


@router.post("/plan/replan")
def replan_today(
    body: ReplanRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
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
    db.commit()
    return _persist_new_plan(db, user.id, missed_workout=body.missed_workout)


@router.get("/plan/{plan_id}/trace")
def get_plan_trace(
    plan_id: str,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id)
    valid_ids = {row.id for row in db.scalars(select(Exercise)).all()}
    cleaned = sorted({eid.strip() for eid in body.preferred_exercises if eid.strip() in valid_ids})
    standing = json.loads(profile.standing_constraints_json or "{}")
    standing["preferred_exercises"] = cleaned
    profile.standing_constraints_json = json.dumps(standing)
    db.commit()
    plan_bundle = _persist_new_plan(db, user.id)
    return {"preferred_exercises": cleaned, "plan_bundle": plan_bundle}


@router.get("/constraints/promotions")
def get_constraint_promotions(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
    return {"items": detect_standing_promotions(db, user.id)}


@router.post("/constraints/promote")
def promote_constraint(
    body: ConstraintPromotionRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, profile = _require_user(db, x_user_id)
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
    db.commit()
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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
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
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, _profile = _require_user(db, x_user_id)
    nutr = assess_nutrition_window(db, user.id, days=7)
    sets_logged = db.query(Event).filter(Event.user_id == user.id, Event.event_type == "workout_logged").count()
    plans_count = db.query(Plan).filter(Plan.user_id == user.id).count()
    fbs = db.scalars(
        select(RecommendationFeedback).where(RecommendationFeedback.user_id == user.id)
    ).all()
    accepted = sum(1 for f in fbs if f.action == "accept")
    rejected = sum(1 for f in fbs if f.action == "reject")
    return {
        "complete_food_days": nutr["complete_days"],
        "window_days": nutr["days"],
        "sets_logged": sets_logged,
        "plans_generated": plans_count,
        "feedback_summary": {"accept": accepted, "reject": rejected, "total": len(fbs)},
        "day_completeness": nutr["day_completeness"],
    }


@router.post("/tts")
async def text_to_speech(
    body: TTSRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _user, profile = _require_user(db, x_user_id)
    _require_consent(profile)
    try:
        return await synthesize_speech_cached(
            db,
            body.text,
            speaker=body.speaker,
            language_code=body.language_code,
            pace=body.pace,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SarvamQuotaError as exc:
        raise HTTPException(status_code=402, detail=str(exc)) from exc
    except SarvamRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (SarvamRateLimitError, SarvamUnavailableError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
