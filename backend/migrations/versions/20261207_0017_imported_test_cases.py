"""imported test cases: a test case can belong to a feature without a scenario

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-07 09:00:00

Test cases imported from a team's Excel file are not linked to a scenario yet, so they keep their feature here.
A linked case leaves it empty: its feature comes from its scenario's requirements.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FEATURE_FK = "fk_test_cases_feature_id_features"  # named, so the downgrade can drop it


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("test_cases")}
    if "feature_id" not in columns:
        with op.batch_alter_table("test_cases", schema=None) as batch_op:
            batch_op.add_column(sa.Column("feature_id", sa.Integer(), nullable=True))
            batch_op.create_index(batch_op.f("ix_test_cases_feature_id"), ["feature_id"], unique=False)
            batch_op.create_foreign_key(FEATURE_FK, "features", ["feature_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    with op.batch_alter_table("test_cases", schema=None) as batch_op:
        batch_op.drop_constraint(FEATURE_FK, type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_test_cases_feature_id"))
        batch_op.drop_column("feature_id")
