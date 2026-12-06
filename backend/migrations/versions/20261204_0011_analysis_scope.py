"""analysis scope: which features an analysis covered

An empty list means the whole project, which is what every earlier analysis covered.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-04 14:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("analyses")}
    if "feature_ids" not in columns:  # see 0009: an adopted database can already have it
        with op.batch_alter_table("analyses", schema=None) as batch_op:
            batch_op.add_column(sa.Column("feature_ids", sa.JSON(), nullable=False, server_default="[]"))


def downgrade() -> None:
    with op.batch_alter_table("analyses", schema=None) as batch_op:
        batch_op.drop_column("feature_ids")
