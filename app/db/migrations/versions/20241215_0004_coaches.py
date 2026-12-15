"""Create coaches table.

Revision ID: 20241215_0004
Revises: 20241215_0003
Create Date: 2024-12-15

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20241215_0004"
down_revision: Union[str, None] = "20241215_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create coaches table."""
    op.create_table(
        "coaches",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("organisation", sa.String(length=255), nullable=False),
        sa.Column("team", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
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
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_coaches_status", "coaches", ["status"], unique=False)
    op.create_index("ix_coaches_email", "coaches", ["email"], unique=False)


def downgrade() -> None:
    """Drop coaches table."""
    op.drop_index("ix_coaches_email", table_name="coaches")
    op.drop_index("ix_coaches_status", table_name="coaches")
    op.drop_table("coaches")