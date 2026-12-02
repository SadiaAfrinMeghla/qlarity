"""Tests that the Alembic migrations build exactly the tables our models describe."""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlmodel import SQLModel

from backend.app import models  # noqa: F401  (registers the tables)
from backend.app.db.migrate import BASELINE, alembic_config, run_migrations


def url_for(tmp_path):
    return f"sqlite:///{tmp_path / 'test.db'}"


def make_old_database(url, drop=()):
    """A database as it looked before Alembic: the baseline tables, with no Alembic record.

    Built with migration 0001 (which never changes), not today's models, so later model changes cannot leak in.
    """
    from alembic import command

    command.upgrade(alembic_config(url), BASELINE)
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE alembic_version"))
        for table in drop:
            connection.execute(text(f"DROP TABLE {table}"))
        connection.execute(
            text(
                "INSERT INTO projects (name, description, client, project_type, status, created_at, updated_at) "
                "VALUES ('apext', '', '', 'Web application', 'NOT_STARTED', '2026-12-01', '2026-12-01')"
            )
        )
    engine.dispose()


def differences(url):
    engine = create_engine(url)
    with engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), SQLModel.metadata)
    engine.dispose()
    return diff


def test_migrations_match_the_models(tmp_path):
    """Fails if a model changed without a migration. Fix: alembic revision --autogenerate -m "..." """
    url = url_for(tmp_path)
    run_migrations(url)
    assert differences(url) == []


def test_running_migrations_twice_is_safe(tmp_path):
    url = url_for(tmp_path)
    run_migrations(url)
    run_migrations(url)
    assert differences(url) == []


def test_a_database_made_before_alembic_keeps_its_data(tmp_path):
    url = url_for(tmp_path)
    make_old_database(url)

    run_migrations(url)

    engine = create_engine(url)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT name FROM projects")).scalars().all() == ["apext"]
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    engine.dispose()
    assert version is not None and version >= BASELINE
    assert differences(url) == []


def test_an_old_database_missing_a_baseline_table_gets_it(tmp_path):
    """Your case: made before chunk 8's analyses table, and never restarted since."""
    url = url_for(tmp_path)
    make_old_database(url, drop=("analyses",))

    run_migrations(url)

    engine = create_engine(url)
    assert "analyses" in inspect(engine).get_table_names()
    with engine.connect() as connection:
        assert connection.execute(text("SELECT name FROM projects")).scalars().all() == ["apext"]
    engine.dispose()
    assert differences(url) == []
