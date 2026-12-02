"""Database connection: one engine for the app, one session per request."""

from collections.abc import Generator

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from ..core.config import DATA_DIR, DATABASE_URL

# check_same_thread=False lets FastAPI use the SQLite connection across threads
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


def enable_foreign_keys(db_engine: Engine) -> None:
    """SQLite ignores links between tables unless this is switched on for every connection."""

    @event.listens_for(db_engine, "connect")
    def _on_connect(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


enable_foreign_keys(engine)


def init_db() -> None:
    """Create the data folder and any missing tables."""
    DATA_DIR.mkdir(exist_ok=True)
    from .. import models  # noqa: F401  (importing registers the tables)

    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """Give each API request its own database session, closed afterwards."""
    with Session(engine) as session:
        yield session
