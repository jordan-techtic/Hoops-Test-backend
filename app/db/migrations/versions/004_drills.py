"""drills table

Revision ID: 004_drills
Revises: 003_colors
Create Date: 2026-12-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "004_drills"
down_revision: Union[str, None] = "003_colors"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create drills table for super-admin drill builder."""
    op.create_table(
        "drills",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("drill_name", sa.String(length=100), nullable=False),
        sa.Column("court_settings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("player_positions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_drills_drill_name", "drills", ["drill_name"], unique=False)


def downgrade() -> None:
    """Drop drills table."""
    op.drop_index("ix_drills_drill_name", table_name="drills")
    op.drop_table("drills")