"""user_accounts dunning columns

Revision ID: 006_user_accounts
Revises: 005_user_activity_logs
Create Date: 2026-12-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "006_user_accounts"
down_revision: Union[str, None] = "005_user_activity_logs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create user_accounts table with dunning fields."""
    op.create_table(
        "user_accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("stripe_customer_id", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("account_status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("dunning_status", sa.String(length=32), nullable=False, server_default="none"),
        sa.Column("grace_period_end", sa.DateTime(timezone=True), nullable=True),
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
    op.create_index(
        "ix_user_accounts_stripe_customer_id",
        "user_accounts",
        ["stripe_customer_id"],
        unique=True,
    )
    op.create_index("ix_user_accounts_account_status", "user_accounts", ["account_status"])
    op.create_index("ix_user_accounts_dunning_status", "user_accounts", ["dunning_status"])


def downgrade() -> None:
    """Drop user_accounts table."""
    op.drop_index("ix_user_accounts_dunning_status", table_name="user_accounts")
    op.drop_index("ix_user_accounts_account_status", table_name="user_accounts")
    op.drop_index("ix_user_accounts_stripe_customer_id", table_name="user_accounts")
    op.drop_table("user_accounts")