from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.context.events import append_event, list_user_events
from app.context.snapshot import build_snapshot
from app.core.config import settings
from app.db.models import Interpretation, Profile, User
from app.db.seed import DEMO_USER_ID, ensure_demo_user, utc_now_iso
from app.db.session import get_db
from app.interpret.extraction import extract_proposal
from app.interpret.schemas import RippleExtractionProposal
from app.sarvam.client import (
    SarvamQuotaError,
    SarvamRateLimitError,
    SarvamRequestError,
    SarvamUnavailableError,
)
from app.sarvam.stt import transcribe_audio

router = APIRouter(prefix="/api")


class ConsentRequest(BaseModel):
    accepted: bool


class InterpretRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class ConfirmRequest(BaseModel):
    edited_proposal: RippleExtractionProposal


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
    if not body.accepted:
        raise HTTPException(status_code=400, detail="Consent must be explicitly accepted.")
    _user, profile = _require_user(db, x_user_id)
    profile.consent_sarvam_at = utc_now_iso()
    db.commit()
    return {"accepted": True, "consent_sarvam_at": profile.consent_sarvam_at}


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
    row = Interpretation(
        id=interp_id,
        user_id=user.id,
        raw_text=text,
        proposal_json=json.dumps(proposal_dict, ensure_ascii=False),
        resolved_json="{}",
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
        ev = append_event(
            db,
            user_id=user.id,
            event_type="meal_logged",
            payload={"items": [m.model_dump() for m in p.meal_items], "raw_text": interp.raw_text},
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

    snapshot = build_snapshot(db, user.id)
    events = list_user_events(db, user.id)
    return {
        "confirmed": True,
        "interpretation_id": interp.id,
        "events_created": created_ids,
        "snapshot_hash": snapshot.snapshot_hash,
        "snapshot": snapshot.model_dump(),
        "events": events,
    }
