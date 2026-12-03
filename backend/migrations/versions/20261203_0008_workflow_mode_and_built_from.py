"""workflow mode on projects, and a "built from" record on plans, scenario sets and test case sets

Existing projects become "guided", which is how they have always worked (the app blocks work on unapproved
inputs), so nothing changes for them. New projects start "flexible". Existing outputs get a built-from record
filled in from the baselines they already have.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-03 23:30:00
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OUTPUT_TABLES = ("test_plans", "scenario_sets", "test_case_sets")


def upgrade() -> None:
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("workflow_mode", sqlmodel.sql.sqltypes.AutoString(), nullable=False, server_default="guided")
        )
    for table in OUTPUT_TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(sa.Column("built_from", sa.JSON(), nullable=False, server_default="[]"))
    _fill_built_from()


def _entry(kind: str, row_id: int | None, version: int | None, approved: bool) -> dict:
    return {"type": kind, "id": row_id, "version": version, "approved": approved}


def _fill_built_from() -> None:
    connection = op.get_bind()

    def save(table: str, row_id: int, entries: list[dict]) -> None:
        connection.execute(
            sa.text(f"UPDATE {table} SET built_from = :value WHERE id = :id"),
            {"value": json.dumps(entries), "id": row_id},
        )

    def plan_entry(plan_id: int | None) -> list[dict]:
        row = connection.execute(
            sa.text("SELECT id, version, status FROM test_plans WHERE id = :id"), {"id": plan_id}
        ).first()
        return [_entry("plan", row.id, row.version, row.status == "APPROVED")] if row else []

    for row in connection.execute(sa.text("SELECT id, requirements_approved_at FROM test_plans")).all():
        save("test_plans", row.id, [_entry("requirements", None, None, row.requirements_approved_at is not None)])

    for row in connection.execute(sa.text("SELECT id, plan_id, requirements_approved_at FROM scenario_sets")).all():
        requirements = _entry("requirements", None, None, row.requirements_approved_at is not None)
        save("scenario_sets", row.id, [requirements, *plan_entry(row.plan_id)])

    for row in connection.execute(sa.text("SELECT id, scenario_set_id FROM test_case_sets")).all():
        scenarios = connection.execute(
            sa.text("SELECT id, version, status, plan_id, requirements_approved_at FROM scenario_sets WHERE id = :id"),
            {"id": row.scenario_set_id},
        ).first()
        if scenarios is None:
            continue
        entries = [
            _entry("scenarios", scenarios.id, scenarios.version, scenarios.status == "APPROVED"),
            *plan_entry(scenarios.plan_id),
            _entry("requirements", None, None, scenarios.requirements_approved_at is not None),
        ]
        save("test_case_sets", row.id, entries)


def downgrade() -> None:
    for table in reversed(OUTPUT_TABLES):
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_column("built_from")
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.drop_column("workflow_mode")
