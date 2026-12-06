"""Requirement fingerprints, and the migration that fills them in."""

import json

from alembic import command
from sqlalchemy import create_engine, text

from backend.app.db.migrate import alembic_config
from backend.app.models import Requirement
from backend.app.services import fingerprints


def requirement(**fields):
    return Requirement(project_id=1, code="REQ-001", title="Cart", **fields)


def test_the_same_wording_gives_the_same_fingerprint_whatever_the_case_or_spacing():
    a = fingerprints.compute(requirement(description="Add items."), [])
    b = fingerprints.compute(requirement(description="  add   ITEMS. "), [])
    assert a == b


def test_wording_type_module_and_answers_each_change_the_fingerprint():
    base = fingerprints.compute(requirement(description="Add items."), [("How many?", "10")])
    assert base != fingerprints.compute(requirement(description="Add up to 10 items."), [("How many?", "10")])
    assert base != fingerprints.compute(
        requirement(description="Add items.", type="Non-functional"), [("How many?", "10")]
    )
    assert base != fingerprints.compute(requirement(description="Add items.", module="Shop"), [("How many?", "10")])
    assert base != fingerprints.compute(requirement(description="Add items."), [("How many?", "20")])
    assert base != fingerprints.compute(requirement(description="Add items."), [])


def test_the_order_of_answers_does_not_matter():
    a = fingerprints.compute(requirement(), [("a", "1"), ("b", "2")])
    assert a == fingerprints.compute(requirement(), [("b", "2"), ("a", "1")])


def test_the_status_does_not_change_the_fingerprint():
    assert fingerprints.compute(requirement(status="Vague"), []) == fingerprints.compute(
        requirement(status="Confirmed"), []
    )


def test_reasons_name_changed_removed_and_added_requirements():
    saved = {"REQ-001": "a", "REQ-002": "b", "REQ-003": "c"}
    now = {"REQ-001": "a", "REQ-002": "X", "REQ-004": "d"}
    assert fingerprints.reasons(saved, now, "the plan was made") == [
        "REQ-002 changed after the plan was made.",
        "REQ-003 was removed after the plan was made.",
        "REQ-004 was added after the plan was made.",
    ]
    assert fingerprints.reasons(now, now, "the plan was made") == []


def test_the_migration_recipe_matches_the_apps_recipe():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).parents[1] / "migrations" / "versions" / "20261204_0010_requirement_fingerprints.py"
    spec = importlib.util.spec_from_file_location("m0010", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    answers = [("How many?", "10"), ("Which?", "Visa")]
    ours = fingerprints.compute(requirement(module="Shop", description="Add items."), answers)
    assert module.fingerprint("Shop", "Cart", "Add items.", "Functional", answers) == ours


# ---- the migration ----


def database_at_0009(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    command.upgrade(alembic_config(url), "0009")
    engine = create_engine(url)
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO projects (name, description, client, project_type, status, created_at, updated_at, "
                "requirements_approved_at) VALUES ('alpha', '', '', 'Web application', 'NOT_STARTED', '2026-12-01', "
                "'2026-12-01', '2026-12-02')"
            )
        )
        c.execute(
            text(
                "INSERT INTO requirements (project_id, code, module, title, description, type, status, source, "
                "quote, origin, created_at) VALUES (1, 'REQ-001', 'M', 'Cart', '', 'Functional', 'Confirmed', '', "
                "'', 'AI', '2026-12-01')"
            )
        )
        c.execute(
            text(
                "INSERT INTO questions (project_id, code, requirement_code, question, reason, suggested_answer, "
                "answer, status, created_at) VALUES (1, 'Q-01', 'REQ-001', 'How many?', '', '', '10', 'ANSWERED', "
                "'2026-12-01')"
            )
        )
        for version, approved in ((1, "2026-12-02"), (2, "2026-12-01")):  # v2 is already out of date
            c.execute(
                text(
                    "INSERT INTO test_plans (project_id, version, sections, warnings, notes, status, provider, model, "
                    "requirements_approved_at, created_at, built_from) VALUES (1, :v, '[]', '[]', '', 'DRAFT', 'x', "
                    "'', :a, '2026-12-01', '[]')"
                ),
                {"v": version, "a": approved},
            )
        c.execute(
            text(
                "INSERT INTO scenario_sets (project_id, version, status, warnings, provider, model, "
                "requirements_approved_at, created_at, built_from) VALUES (1, 1, 'DRAFT', '[]', 'x', '', "
                "'2026-12-02', '2026-12-01', '[]')"
            )
        )
        c.execute(text("INSERT INTO scenarios (set_id, code, module, title, description, type, priority) "
                       "VALUES (1, 'TS-001', 'M', 'T', '', 'POSITIVE', 'MEDIUM')"))  # fmt: skip
        for title in ("Cart", "Old title"):
            code = "REQ-001" if title == "Cart" else "REQ-009"
            c.execute(
                text(
                    "INSERT INTO scenario_requirements (scenario_id, requirement_code, requirement_title) "
                    "VALUES (1, :c, :t)"
                ),
                {"c": code, "t": title},
            )
    engine.dispose()
    return url


def test_the_migration_keeps_up_to_date_outputs_up_to_date(tmp_path):
    url = database_at_0009(tmp_path)
    command.upgrade(alembic_config(url), "head")
    engine = create_engine(url)
    expected = fingerprints.compute(requirement(module="M"), [("How many?", "10")])
    with engine.connect() as c:
        plans = [json.loads(v) for v in c.execute(text("SELECT requirement_fingerprints FROM test_plans ORDER BY id"))
                 .scalars()]  # fmt: skip
        sets = [json.loads(v) for v in c.execute(text("SELECT requirement_fingerprints FROM scenario_sets")).scalars()]
        links = c.execute(
            text("SELECT requirement_code, requirement_fingerprint FROM scenario_requirements ORDER BY id")
        ).all()
    engine.dispose()
    assert plans == [{"REQ-001": expected}, {}]  # v2 was already out of date, so it still needs review
    assert sets == [{"REQ-001": expected}]
    assert [tuple(row) for row in links] == [("REQ-001", expected), ("REQ-009", "")]


def test_the_migration_can_be_undone(tmp_path):
    url = database_at_0009(tmp_path)
    command.upgrade(alembic_config(url), "head")
    command.downgrade(alembic_config(url), "0009")
    engine = create_engine(url)
    with engine.connect() as c:
        columns = [row[1] for row in c.execute(text("PRAGMA table_info(scenario_requirements)"))]
        assert c.execute(text("SELECT COUNT(*) FROM test_plans")).scalar() == 2
    engine.dispose()
    assert "requirement_fingerprint" not in columns
