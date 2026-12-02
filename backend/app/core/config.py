"""App settings: paths and configuration in one place."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Project root: config.py -> core -> app -> backend -> root
BASE_DIR = Path(__file__).resolve().parents[3]

FRONTEND_DIR = BASE_DIR / "frontend"
DATA_DIR = BASE_DIR / "data"
DATABASE_URL = f"sqlite:///{DATA_DIR / 'qlarity.db'}"

UPLOAD_DIR = DATA_DIR / "uploads"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB
ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

# ---- AI model settings, read from the .env file in the project root ----
load_dotenv(BASE_DIR / ".env")  # does nothing if .env is missing; real environment variables win


@dataclass(frozen=True)
class AISettings:
    provider: str
    gemini_api_key: str
    gemini_model: str


def get_ai_settings() -> AISettings:
    """Read the AI settings now, so a changed .env or environment is picked up."""
    return AISettings(
        provider=os.getenv("AI_PROVIDER", "gemini").strip().lower(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "").strip(),
    )
