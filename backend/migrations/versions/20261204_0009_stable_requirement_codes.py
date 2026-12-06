"""stable requirement codes: a counter on projects and a "what changed" summary on analyses

The counter starts at the highest REQ number a project already uses, so a code that is in use (or was in use
before) is never handed out again.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-04 09:00:00
"""

import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.add_column(sa.Column("requirement_counter", sa.Integer(), nullable=False, server_default="0"))
    connection = op.get_bind()
    # A database made before Alembic may have had its analyses table created from today's models (see
    # db/migrate.py), which already has this column.
    if "changes" not in {column["name"] for column in sa.inspect(connection).get_columns("analyses")}:
        with op.batch_alter_table("analyses", schema=None) as batch_op:
            batch_op.add_column(sa.Column("changes", sa.JSON(), nullable=False, server_default="{}"))

    highest: dict[int, int] = {}
    for project_id, code in connection.execute(sa.text("SELECT project_id, code FROM requirements")):
        match = re.fullmatch(r"REQ-(\d+)", code)
        if match:
            highest[project_id] = max(highest.get(project_id, 0), int(match.group(1)))
    for project_id, number in highest.items():
        connection.execute(
            sa.text("UPDATE projects SET requirement_counter = :n WHERE id = :id"), {"n": number, "id": project_id}
        )


def downgrade() -> None:
    with op.batch_alter_table("analyses", schema=None) as batch_op:
        batch_op.drop_column("changes")
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.drop_column("requirement_counter")
