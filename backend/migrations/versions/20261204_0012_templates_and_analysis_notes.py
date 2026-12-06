"""templates (shared by every project), and the notes and template an analysis was made with

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-04 16:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "templates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=False),
        sa.Column("instructions", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kind", "name"),
    )
    with op.batch_alter_table("templates", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_templates_kind"), ["kind"], unique=False)
    # see 0009: a database adopted from before Alembic can already have these columns
    have = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("analyses")}
    with op.batch_alter_table("analyses", schema=None) as batch_op:
        if "notes" not in have:
            batch_op.add_column(
                sa.Column("notes", sqlmodel.sql.sqltypes.AutoString(), nullable=False, server_default="")
            )
        if "template_name" not in have:
            batch_op.add_column(
                sa.Column("template_name", sqlmodel.sql.sqltypes.AutoString(), nullable=False, server_default="")
            )


def downgrade() -> None:
    with op.batch_alter_table("analyses", schema=None) as batch_op:
        batch_op.drop_column("template_name")
        batch_op.drop_column("notes")
    with op.batch_alter_table("templates", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_templates_kind"))
    op.drop_table("templates")
