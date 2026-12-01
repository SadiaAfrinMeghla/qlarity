"""Database connection: one engine for the app, one session per request."""

from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from ..core.config import DATA_DIR, DATABASE_URL

# check_same_thread=False lets FastAPI use the SQLite connection across threads
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


def init_db() -> None:
    """Create the data folder and any missing tables."""
    DATA_DIR.mkdir(exist_ok=True)
    from .. import models  # noqa: F401  (importing registers the tables)

    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """Give each API request its own database session, closed afterwards."""
    with Session(engine) as session:
        yield session
