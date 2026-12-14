"""user_activity_logs table

Revision ID: 005_user_activity_logs
Revises: 004_drills
Create Date: 2026-12-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "005_user_activity_logs"
down_revision: Union[str, None] = "004_drills"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create user_activity_logs table."""
    op.create_table(
        "user_activity_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=255), nullable=False),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_user_activity_logs_user_id", "user_activity_logs", ["user_id"])
    op.create_index("ix_user_activity_logs_action", "user_activity_logs", ["action"])
    op.create_index("ix_user_activity_logs_timestamp", "user_activity_logs", ["timestamp"])


def downgrade() -> None:
    """Drop user_activity_logs table."""
    op.drop_index("ix_user_activity_logs_timestamp", table_name="user_activity_logs")
    op.drop_index("ix_user_activity_logs_action", table_name="user_activity_logs")
    op.drop_index("ix_user_activity_logs_user_id", table_name="user_activity_logs")
    op.drop_table("user_activity_logs")