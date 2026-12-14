"""subscription billing columns

Revision ID: 009_subscription_billing
Revises: 008_audit_logs
Create Date: 2026-12-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "009_subscription_billing"
down_revision: Union[str, None] = "008_audit_logs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add billing fields for Stripe proration on subscriptions."""
    op.add_column(
        "subscriptions",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "subscriptions",
        sa.Column("stripe_plan_id", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "subscriptions",
        sa.Column("last_proration_amount", sa.Numeric(precision=12, scale=2), nullable=True),
    )
    op.create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])


def downgrade() -> None:
    """Remove billing columns."""
    op.drop_index("ix_subscriptions_user_id", table_name="subscriptions")
    op.drop_column("subscriptions", "last_proration_amount")
    op.drop_column("subscriptions", "stripe_plan_id")
    op.drop_column("subscriptions", "user_id")