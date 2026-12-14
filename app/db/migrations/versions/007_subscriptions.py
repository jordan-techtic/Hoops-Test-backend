"""subscriptions and status audit tables

Revision ID: 007_subscriptions
Revises: 006_user_accounts
Create Date: 2026-12-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "007_subscriptions"
down_revision: Union[str, None] = "006_user_accounts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create subscriptions tables for trial auto-expiry."""
    op.create_table(
        "subscriptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("plan_type", sa.String(length=32), nullable=False, server_default="trial"),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("stripe_subscription_id", sa.String(length=255), nullable=True),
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
    op.create_index("ix_subscriptions_status", "subscriptions", ["status"])
    op.create_index("ix_subscriptions_expiry_date", "subscriptions", ["expiry_date"])

    op.create_table(
        "subscription_status_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("subscription_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_subscription_status_logs_subscription_id",
        "subscription_status_logs",
        ["subscription_id"],
    )
    op.create_index(
        "ix_subscription_status_logs_created_at",
        "subscription_status_logs",
        ["created_at"],
    )


def downgrade() -> None:
    """Drop subscription tables."""
    op.drop_index("ix_subscription_status_logs_created_at", table_name="subscription_status_logs")
    op.drop_index(
        "ix_subscription_status_logs_subscription_id",
        table_name="subscription_status_logs",
    )
    op.drop_table("subscription_status_logs")
    op.drop_index("ix_subscriptions_expiry_date", table_name="subscriptions")
    op.drop_index("ix_subscriptions_status", table_name="subscriptions")
    op.drop_table("subscriptions")