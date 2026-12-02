"""Alembic setup: which database to change, and what the tables should look like (our SQLModel models)."""

from alembic import context
from sqlalchemy import create_engine
from sqlmodel import SQLModel

from backend.app import models  # noqa: F401  (registers every table on SQLModel.metadata)
from backend.app.core.config import DATABASE_URL

target_metadata = SQLModel.metadata


def run_migrations() -> None:
    url = context.config.attributes.get("url") or DATABASE_URL  # tests can point at another database
    engine = create_engine(url)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,  # SQLite cannot alter columns in place; batch mode rebuilds the table safely
        )
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
