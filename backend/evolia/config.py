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
    admin_api_key: str
    ai_rate_limit_per_min: int
    mutating_rate_limit_per_min: int
    is_vercel: bool


def load_config() -> EvoliaConfig:
    raw_origins = os.getenv(
        "EVOLIA_CORS_ORIGINS",
        "https://evolia-observatory.vercel.app,http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
    )
    origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
    is_vercel = os.getenv("VERCEL") == "1"
    data_dir = os.getenv("EVOLIA_DATA_DIR", "").strip()
    if data_dir:
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        default_db_path = (Path(data_dir) / "evolia_universe.db").as_posix()
    else:
        default_db_path = (
            "/tmp/evolia_universe.db"
            if (is_vercel or not os.access(BACKEND_DIR, os.W_OK))
            else (BACKEND_DIR / "evolia_universe.db").as_posix()
        )
    return EvoliaConfig(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip().strip('"').strip("'"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
        database_url=os.getenv("DATABASE_URL", f"sqlite:///{default_db_path}"),
        host=os.getenv("EVOLIA_HOST", "127.0.0.1"),
        port=int(os.getenv("EVOLIA_PORT", "8000")),
        cors_origins=origins,
        god_mode_enabled=os.getenv("EVOLIA_GOD_MODE_ENABLED", "false").lower() == "true",
        admin_api_key=os.getenv("EVOLIA_ADMIN_KEY", "").strip().strip('"').strip("'"),
        ai_rate_limit_per_min=int(os.getenv("EVOLIA_AI_RATE_LIMIT_PER_MIN", "30")),
        mutating_rate_limit_per_min=int(os.getenv("EVOLIA_MUTATION_RATE_LIMIT_PER_MIN", "120")),
        is_vercel=is_vercel,
    )


CONFIG = load_config()
