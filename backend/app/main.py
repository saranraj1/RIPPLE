from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
import math

from app.api.routes import router as api_router
from app.core.config import REPO_ROOT, settings
from app.db.session import init_db
from app.sarvam.client import close_shared_client


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    try:
        yield
    finally:
        await close_shared_client()


app = FastAPI(
    title="RIPPLE API",
    version="0.1.0",
    description="Context-aware adaptive fitness intelligence API (Day 1 vertical slice).",
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)


def _sanitize_json_value(val):
    if isinstance(val, float) and not math.isfinite(val):
        return str(val)
    if isinstance(val, dict):
        return {k: _sanitize_json_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_sanitize_json_value(v) for v in val]
    return val


@app.exception_handler(RequestValidationError)
async def _safe_validation_exception_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"detail": _sanitize_json_value(jsonable_encoder(exc.errors()))},
    )


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(self), geolocation=(), microphone=(self)")
    if settings.is_production:
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-User-Id", "Authorization"],
)

app.include_router(api_router)

# Serve built Vite frontend automatically when present (single-origin prod / Docker)
_frontend_dist: Path = (REPO_ROOT / "frontend" / "dist").resolve()
if _frontend_dist.exists():
    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Not Found")
        if full_path:
            candidate = (_frontend_dist / full_path).resolve()
            if candidate.is_relative_to(_frontend_dist) and candidate.is_file():
                return FileResponse(str(candidate))
        index_file = _frontend_dist / "index.html"
        if index_file.is_file():
            return FileResponse(
                str(index_file),
                headers={"Cache-Control": "no-cache"},
            )
        raise HTTPException(status_code=404, detail="Not Found")
