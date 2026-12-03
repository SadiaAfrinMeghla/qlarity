"""features: named parts of a project, files linked to features, requirements in a feature

Every existing project gets one feature, "General". All its files are linked to it and all its requirements are
moved into it, so nothing is lost and nothing changes meaning.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-02 23:40:00
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FEATURE_FK = "fk_requirements_feature_id_features"  # named, so the downgrade can drop it


def upgrade() -> None:
    op.create_table(
        "features",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "name"),
    )
    with op.batch_alter_table("features", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_features_project_id"), ["project_id"], unique=False)

    op.create_table(
        "file_features",
        sa.Column("file_id", sa.Integer(), nullable=False),
        sa.Column("feature_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["feature_id"], ["features.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["file_id"], ["requirement_files.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("file_id", "feature_id"),
    )
    with op.batch_alter_table("file_features", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_file_features_feature_id"), ["feature_id"], unique=False)

    with op.batch_alter_table("requirements", schema=None) as batch_op:
        batch_op.add_column(sa.Column("feature_id", sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f("ix_requirements_feature_id"), ["feature_id"], unique=False)
        batch_op.create_foreign_key(FEATURE_FK, "features", ["feature_id"], ["id"], ondelete="SET NULL")

    _move_existing_data_into_general()


def _move_existing_data_into_general() -> None:
    connection = op.get_bind()
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")  # stored as UTC text, the same way the app stores dates
    connection.execute(
        sa.text(
            "INSERT INTO features (project_id, name, position, created_at) "
            "SELECT id, 'General', 0, :now FROM projects"
        ),
        {"now": now},
    )
    connection.execute(
        sa.text(
            "INSERT INTO file_features (file_id, feature_id) "
            "SELECT f.id, ft.id FROM requirement_files f JOIN features ft ON ft.project_id = f.project_id"
        )
    )
    connection.execute(
        sa.text(
            "UPDATE requirements SET feature_id = "
            "(SELECT ft.id FROM features ft WHERE ft.project_id = requirements.project_id)"
        )
    )


def downgrade() -> None:
    with op.batch_alter_table("requirements", schema=None) as batch_op:
        batch_op.drop_constraint(FEATURE_FK, type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_requirements_feature_id"))
        batch_op.drop_column("feature_id")

    with op.batch_alter_table("file_features", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_file_features_feature_id"))
    op.drop_table("file_features")

    with op.batch_alter_table("features", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_features_project_id"))
    op.drop_table("features")
