"""App settings: paths and configuration in one place."""

from pathlib import Path

# Project root: config.py -> core -> app -> backend -> root
BASE_DIR = Path(__file__).resolve().parents[3]

FRONTEND_DIR = BASE_DIR / "frontend"
DATA_DIR = BASE_DIR / "data"
DATABASE_URL = f"sqlite:///{DATA_DIR / 'qlarity.db'}"
