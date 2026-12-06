"""requirement external reference: an optional Jira key (or other outside ID) typed by a person

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-04 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("requirements")}
    if "external_ref" not in columns:  # see 0009: an adopted database can already have it
        with op.batch_alter_table("requirements", schema=None) as batch_op:
            batch_op.add_column(
                sa.Column(
                    "external_ref", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False, server_default=""
                )
            )


def downgrade() -> None:
    with op.batch_alter_table("requirements", schema=None) as batch_op:
        batch_op.drop_column("external_ref")
