"""Add email_status_updates table.

Revision ID: 20241215_0002
Revises: 20241215_0001
Create Date: 2024-12-15

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20241215_0002"
down_revision: Union[str, None] = "20241215_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create email_status_updates table."""
    op.create_table(
        "email_status_updates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("event", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="webhook"),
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
    op.create_index(
        "ix_email_status_updates_email",
        "email_status_updates",
        ["email"],
        unique=False,
    )
    op.create_index(
        "ix_email_status_updates_email_created_at",
        "email_status_updates",
        ["email", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    """Drop email_status_updates table."""
    op.drop_index("ix_email_status_updates_email_created_at", table_name="email_status_updates")
    op.drop_index("ix_email_status_updates_email", table_name="email_status_updates")
    op.drop_table("email_status_updates")