"""test case formats: the team's own test case layout, picked per project; extra column values on test cases

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-05 03:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FORMAT_FK = "fk_projects_test_case_format_id_test_case_formats"


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table("test_case_formats"):
        op.create_table(
            "test_case_formats",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=False),
            sa.Column("columns", sa.JSON(), nullable=False),
            sa.Column("id_prefix", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("id_digits", sa.Integer(), nullable=False),
            sa.Column("numbering", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("examples", sa.JSON(), nullable=False),
            sa.Column("style", sa.JSON(), nullable=False),
            sa.Column("source", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("name"),
        )
    if "fields" not in _columns("test_cases"):
        with op.batch_alter_table("test_cases", schema=None) as batch_op:
            batch_op.add_column(sa.Column("fields", sa.JSON(), nullable=False, server_default="{}"))
    if "test_case_format_id" not in _columns("projects"):
        with op.batch_alter_table("projects", schema=None) as batch_op:
            batch_op.add_column(sa.Column("test_case_format_id", sa.Integer(), nullable=True))
            batch_op.create_foreign_key(
                FORMAT_FK, "test_case_formats", ["test_case_format_id"], ["id"], ondelete="SET NULL"
            )


def downgrade() -> None:
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.drop_constraint(FORMAT_FK, type_="foreignkey")
        batch_op.drop_column("test_case_format_id")
    with op.batch_alter_table("test_cases", schema=None) as batch_op:
        batch_op.drop_column("fields")
    op.drop_table("test_case_formats")
