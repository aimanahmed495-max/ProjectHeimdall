"""Add persisted camera detection profile.

Revision ID: 8f41e2c6a903
Revises: 0dafecf04f65
"""

import sqlalchemy as sa
from alembic import op

revision = "8f41e2c6a903"
down_revision = "0dafecf04f65"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Backfill existing cameras with general detection behavior."""
    op.add_column(
        "camera_states",
        sa.Column(
            "detection_profile", sa.String(20), nullable=False, server_default="general"
        ),
    )
    op.create_check_constraint(
        "ck_camera_states_detection_profile",
        "camera_states",
        "detection_profile IN ('general', 'vehicle') "
        "AND (mode = 'Active' OR detection_profile = 'general')",
    )


def downgrade() -> None:
    """Remove only the new constraint and profile column."""
    op.drop_constraint(
        "ck_camera_states_detection_profile", "camera_states", type_="check"
    )
    op.drop_column("camera_states", "detection_profile")
