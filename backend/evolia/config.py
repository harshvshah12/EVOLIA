"""EVOLIA Configuration & Security Gateways."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BACKEND_DIR / ".env"
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)


@dataclass(frozen=True)
class EvoliaConfig:
    gemini_api_key: str
    gemini_model: str
    database_url: str
    host: str
    port: int
    cors_origins: tuple[str, ...]
    god_mode_enabled: bool
    ai_rate_limit_per_min: int


def load_config() -> EvoliaConfig:
    raw_origins = os.getenv(
        "EVOLIA_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
    )
    origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
    return EvoliaConfig(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip().strip('"').strip("'"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3-flash-preview").strip() or "gemini-3-flash-preview",
        database_url=os.getenv("DATABASE_URL", f"sqlite:///{(BACKEND_DIR / 'evolia_universe.db').as_posix()}"),
        host=os.getenv("EVOLIA_HOST", "127.0.0.1"),
        port=int(os.getenv("EVOLIA_PORT", "8000")),
        cors_origins=origins,
        god_mode_enabled=os.getenv("EVOLIA_GOD_MODE_ENABLED", "false").lower() == "true",
        ai_rate_limit_per_min=int(os.getenv("EVOLIA_AI_RATE_LIMIT_PER_MIN", "30")),
    )


CONFIG = load_config()
