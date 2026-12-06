"""approval per feature: requirements, scenarios and test cases can be approved one feature at a time

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-05 01:30:00

Existing approvals are carried over: a project's approved requirements make each of its features approved, and an
approved scenario or test case set counts as approved for every feature of its project.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ALL_FEATURES = "(SELECT json_group_array(features.id) FROM features WHERE features.project_id = {table}.project_id)"


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    if "requirements_approved_at" not in _columns("features"):
        with op.batch_alter_table("features", schema=None) as batch_op:
            batch_op.add_column(sa.Column("requirements_approved_at", sa.DateTime(), nullable=True))
        op.execute(
            "UPDATE features SET requirements_approved_at = "
            "(SELECT projects.requirements_approved_at FROM projects WHERE projects.id = features.project_id)"
        )
    for table in ("scenario_sets", "test_case_sets"):
        if "approved_features" not in _columns(table):
            with op.batch_alter_table(table, schema=None) as batch_op:
                batch_op.add_column(sa.Column("approved_features", sa.JSON(), nullable=False, server_default="[]"))
            op.execute(
                f"UPDATE {table} SET approved_features = {ALL_FEATURES.format(table=table)} WHERE status = 'APPROVED'"
            )
    if "scenario_prints" not in _columns("test_case_sets"):
        with op.batch_alter_table("test_case_sets", schema=None) as batch_op:
            batch_op.add_column(sa.Column("scenario_prints", sa.JSON(), nullable=False, server_default="{}"))


def downgrade() -> None:
    with op.batch_alter_table("test_case_sets", schema=None) as batch_op:
        batch_op.drop_column("scenario_prints")
        batch_op.drop_column("approved_features")
    with op.batch_alter_table("scenario_sets", schema=None) as batch_op:
        batch_op.drop_column("approved_features")
    with op.batch_alter_table("features", schema=None) as batch_op:
        batch_op.drop_column("requirements_approved_at")
