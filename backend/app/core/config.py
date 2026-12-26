from __future__ import annotations

import os
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]

# Load root .env if present (never logs secret values)
load_dotenv(REPO_ROOT / ".env", override=False)

DEFAULT_MAX_AUDIO_BYTES = 10485760  # 10 MB
MAX_ALLOWED_AUDIO_BYTES = 104857600  # 100 MB hard ceiling


def _parse_max_audio_bytes() -> int:
    raw = os.environ.get("RIPPLE_MAX_AUDIO_BYTES", "").strip()
    if not raw:
        return DEFAULT_MAX_AUDIO_BYTES
    try:
        val = int(raw)
    except ValueError as exc:
        raise ValueError(f"RIPPLE_MAX_AUDIO_BYTES must be a positive integer, got {raw!r}") from exc
    if val <= 0 or val > MAX_ALLOWED_AUDIO_BYTES:
        raise ValueError(
            f"RIPPLE_MAX_AUDIO_BYTES must be between 1 and {MAX_ALLOWED_AUDIO_BYTES}, got {val}"
        )
    return val


def _parse_cors_origins() -> list[str]:
    raw = os.environ.get("RIPPLE_CORS_ORIGINS", "").strip()
    if not raw:
        return ["http://localhost:5173", "http://127.0.0.1:5173"]
    return [o.strip() for o in raw.split(",") if o.strip()]


def _parse_database_url() -> str:
    raw = os.environ.get("DATABASE_URL", "").strip()
    if not raw:
        return f"sqlite:///{(BACKEND_ROOT / 'ripple.db').as_posix()}"
    # Normalize Render/Heroku-style postgres:// URLs for SQLAlchemy 2 + psycopg3
    if raw.startswith("postgres://"):
        return "postgresql+psycopg://" + raw[len("postgres://") :]
    if raw.startswith("postgresql://") and "+psycopg" not in raw:
        return "postgresql+psycopg://" + raw[len("postgresql://") :]
    return raw


def _parse_session_secret() -> str:
    raw = os.environ.get("RIPPLE_SESSION_SECRET", "").strip()
    if raw:
        return raw
    if os.environ.get("RIPPLE_ENV", "development").strip().lower() == "production":
        raise ValueError("RIPPLE_SESSION_SECRET must be set in production.")
    return secrets.token_urlsafe(32)


@dataclass
class Settings:
    env: str = field(default_factory=lambda: os.environ.get("RIPPLE_ENV", "development"))
    database_url: str = field(default_factory=_parse_database_url)
    session_secret: str = field(default_factory=_parse_session_secret)
    session_ttl_seconds: int = 7 * 24 * 3600  # 7 days
    cors_origins: list[str] = field(default_factory=_parse_cors_origins)
    sarvam_api_key: str = field(default_factory=lambda: os.environ.get("SARVAM_API_KEY", "").strip())
    sarvam_cloned_voice_id: str = field(
        default_factory=lambda: os.environ.get("SARVAM_CLONED_VOICE_ID", "").strip()
    )
    sarvam_samvaad_api_key: str = field(
        default_factory=lambda: os.environ.get("SARVAM_SAMVAAD_API_KEY", "").strip()
    )
    sarvam_org_id: str = field(default_factory=lambda: os.environ.get("SARVAM_ORG_ID", "").strip())
    sarvam_workspace_id: str = field(
        default_factory=lambda: os.environ.get("SARVAM_WORKSPACE_ID", "").strip()
    )
    sarvam_voice_agent_id: str = field(
        default_factory=lambda: os.environ.get("SARVAM_VOICE_AGENT_ID", "").strip()
    )
    sarvam_voice_agent_deployment_id: str = field(
        default_factory=lambda: os.environ.get("SARVAM_VOICE_AGENT_DEPLOYMENT_ID", "").strip()
    )
    sarvam_voice_agent_phone: str = field(
        default_factory=lambda: os.environ.get("SARVAM_VOICE_AGENT_PHONE", "").strip()
    )
    sarvam_webhook_secret: str = field(
        default_factory=lambda: os.environ.get("SARVAM_WEBHOOK_SECRET", "").strip()
    )
    sarvam_managed_agent_id: str = field(
        default_factory=lambda: os.environ.get("SARVAM_MANAGED_AGENT_ID", "").strip()
    )
    sarvam_base_url: str = "https://api.sarvam.ai"
    sarvam_v2_base_url: str = "https://api.sarvam.ai/v2"
    sarvam_apps_base_url: str = "https://apps.sarvam.ai/api"
    sarvam_managed_agents_base_url: str = "https://chat.sarvamclaw.sarvam.ai"
    max_audio_bytes: int = field(default_factory=_parse_max_audio_bytes)
    connect_timeout_s: float = 5.0
    stt_timeout_s: float = 15.0
    llm_timeout_s: float = 12.0
    tts_timeout_s: float = 10.0
    translit_timeout_s: float = 5.0
    # In-memory 402 circuit breaker timestamp
    _quota_broken_until: float = 0.0

    @property
    def is_production(self) -> bool:
        return self.env.strip().lower() == "production"

    @property
    def enable_demo(self) -> bool:
        raw = os.environ.get("RIPPLE_ENABLE_DEMO", "").strip().lower()
        if raw in {"1", "true", "yes", "on"}:
            return True
        if raw in {"0", "false", "no", "off"}:
            return False
        return not self.is_production

    def trip_quota_breaker(self, cooldown_s: float = 600.0) -> None:
        self._quota_broken_until = time.monotonic() + cooldown_s

    def sarvam_mode(self) -> str:
        if not self.sarvam_api_key:
            return "degraded_manual"
        if time.monotonic() < self._quota_broken_until:
            return "degraded_manual"
        return "live"

    def voice_agent_mode(self) -> str:
        if not (
            self.sarvam_samvaad_api_key
            and self.sarvam_org_id
            and self.sarvam_workspace_id
            and self.sarvam_voice_agent_id
        ):
            return "fallback_inapp"
        if time.monotonic() < self._quota_broken_until:
            return "fallback_inapp"
        return "live"

    def managed_agent_mode(self) -> str:
        if not (self.sarvam_api_key and self.sarvam_managed_agent_id):
            return "degraded_manual"
        if time.monotonic() < self._quota_broken_until:
            return "degraded_manual"
        return "live"

    def voice_agent_mode(self) -> str:
        if not (
            self.sarvam_samvaad_api_key
            and self.sarvam_org_id
            and self.sarvam_workspace_id
            and self.sarvam_voice_agent_id
        ):
            return "fallback_inapp"
        if time.monotonic() < self._quota_broken_until:
            return "fallback_inapp"
        return "live"

    def managed_agent_mode(self) -> str:
        if not (self.sarvam_api_key and self.sarvam_managed_agent_id):
            return "degraded_manual"
        if time.monotonic() < self._quota_broken_until:
            return "degraded_manual"
        return "live"


settings = Settings()
