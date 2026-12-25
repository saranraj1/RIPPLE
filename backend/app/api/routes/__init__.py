from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import auth, exercise, nutrition, planning, progress, voice
from app.api.routes.common import (  # noqa: F401
    SESSION_COOKIE_NAME,
    _require_user,
    _sign_session_token,
    _verify_session_token,
)

router = APIRouter(prefix="/api")
router.include_router(auth.router)
router.include_router(voice.router)
router.include_router(nutrition.router)
router.include_router(exercise.router)
router.include_router(planning.router)
router.include_router(progress.router)
