"""Bring the database up to date with Alembic migrations when the app starts."""

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlmodel import SQLModel

from .. import models  # noqa: F401  (registers every table on SQLModel.metadata)
from ..core.config import BASE_DIR, DATABASE_URL

BASELINE = "0001"  # the first migration: the tables that existed before Alembic was added
BASELINE_TABLES = ("projects", "requirement_files", "analyses")


def alembic_config(url: str = DATABASE_URL) -> Config:
    config = Config(str(BASE_DIR / "alembic.ini"))
    config.attributes["url"] = url
    return config


def run_migrations(url: str = DATABASE_URL) -> None:
    """Apply any migrations not yet applied. A database made before Alembic is adopted, not rebuilt."""
    config = alembic_config(url)
    engine = create_engine(url)
    try:
        tables = set(inspect(engine).get_table_names())
        if "projects" in tables and "alembic_version" not in tables:
            # Made before Alembic. Create any baseline table it never got (for example, analyses
            # was added in chunk 8 but only created when the server restarted), then record 0001.
            missing = [SQLModel.metadata.tables[name] for name in BASELINE_TABLES if name not in tables]
            if missing:
                SQLModel.metadata.create_all(engine, tables=missing)
            command.stamp(config, BASELINE)
    finally:
        engine.dispose()
    command.upgrade(config, "head")
