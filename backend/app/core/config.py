from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]

# Load root .env if present (never logs secret values)
load_dotenv(REPO_ROOT / ".env", override=False)


@dataclass
class Settings:
    env: str = field(default_factory=lambda: os.environ.get("RIPPLE_ENV", "development"))
    database_url: str = field(
        default_factory=lambda: os.environ.get(
            "DATABASE_URL", f"sqlite:///{(BACKEND_ROOT / 'ripple.db').as_posix()}"
        )
    )
    sarvam_api_key: str = field(default_factory=lambda: os.environ.get("SARVAM_API_KEY", "").strip())
    sarvam_base_url: str = "https://api.sarvam.ai"
    sarvam_v2_base_url: str = "https://api.sarvam.ai/v2"
    max_audio_bytes: int = field(
        default_factory=lambda: int(os.environ.get("RIPPLE_MAX_AUDIO_BYTES", "10485760"))
    )
    connect_timeout_s: float = 5.0
    stt_timeout_s: float = 15.0
    llm_timeout_s: float = 12.0
    tts_timeout_s: float = 10.0
    translit_timeout_s: float = 5.0
    # In-memory 402 circuit breaker timestamp
    _quota_broken_until: float = 0.0

    def trip_quota_breaker(self, cooldown_s: float = 600.0) -> None:
        self._quota_broken_until = time.monotonic() + cooldown_s

    def sarvam_mode(self) -> str:
        if not self.sarvam_api_key:
            return "degraded_manual"
        if time.monotonic() < self._quota_broken_until:
            return "degraded_manual"
        return "live"


settings = Settings()
