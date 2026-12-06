"""requirement fingerprints: plans, scenario sets and scenario links remember what they were built on

Needs Review now follows real changes to each requirement instead of "the requirements were approved again".
Existing plans and scenario sets that were up to date under the old rule start up to date; the ones that were
already out of date start with no fingerprints, so they still show as needing review.

The fingerprint recipe below is a frozen copy of services/fingerprints.py as of this migration, so this
migration keeps working if the app's recipe changes later. A test checks the two agree today.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-04 11:00:00
"""

import hashlib
import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for table in ("test_plans", "scenario_sets"):
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(sa.Column("requirement_fingerprints", sa.JSON(), nullable=False, server_default="{}"))
    with op.batch_alter_table("scenario_requirements", schema=None) as batch_op:
        batch_op.add_column(sa.Column("requirement_fingerprint", sa.String(), nullable=False, server_default=""))
    _backfill()


def _clean(text: str) -> str:
    return " ".join(text.split()).casefold()


def fingerprint(module: str, title: str, description: str, kind: str, answers: list[tuple[str, str]]) -> str:
    parts = [
        _clean(module),
        _clean(title),
        _clean(description),
        _clean(kind),
        sorted((_clean(question), _clean(answer)) for question, answer in answers),
    ]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:16]


def _backfill() -> None:
    connection = op.get_bind()
    prints: dict[int, dict[str, str]] = {}
    titles: dict[int, dict[str, str]] = {}
    for project_id, code, module, title, description, kind in connection.execute(
        sa.text("SELECT project_id, code, module, title, description, type FROM requirements")
    ).all():
        answers = [
            (row.question, row.answer)
            for row in connection.execute(
                sa.text(
                    "SELECT question, answer FROM questions "
                    "WHERE project_id = :p AND requirement_code = :c AND status = 'ANSWERED'"
                ),
                {"p": project_id, "c": code},
            )
        ]
        prints.setdefault(project_id, {})[code] = fingerprint(module, title, description, kind, answers)
        titles.setdefault(project_id, {})[code] = title

    approved = {
        row.id: row.requirements_approved_at
        for row in connection.execute(sa.text("SELECT id, requirements_approved_at FROM projects"))
    }
    for table in ("test_plans", "scenario_sets"):
        for row in connection.execute(sa.text(f"SELECT id, project_id, requirements_approved_at FROM {table}")).all():
            up_to_date = row.requirements_approved_at == approved.get(row.project_id)
            value = prints.get(row.project_id, {}) if up_to_date else {}
            connection.execute(
                sa.text(f"UPDATE {table} SET requirement_fingerprints = :value WHERE id = :id"),
                {"value": json.dumps(value), "id": row.id},
            )

    links = connection.execute(
        sa.text(
            "SELECT r.id, r.requirement_code, r.requirement_title, s.project_id FROM scenario_requirements r "
            "JOIN scenarios c ON c.id = r.scenario_id JOIN scenario_sets s ON s.id = c.set_id"
        )
    ).all()
    for link in links:
        if titles.get(link.project_id, {}).get(link.requirement_code) == link.requirement_title:
            connection.execute(
                sa.text("UPDATE scenario_requirements SET requirement_fingerprint = :f WHERE id = :id"),
                {"f": prints[link.project_id][link.requirement_code], "id": link.id},
            )


def downgrade() -> None:
    with op.batch_alter_table("scenario_requirements", schema=None) as batch_op:
        batch_op.drop_column("requirement_fingerprint")
    for table in ("scenario_sets", "test_plans"):
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_column("requirement_fingerprints")
