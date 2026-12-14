"""drill description column

Revision ID: 010_drill_description
Revises: 009_subscription_billing
Create Date: 2026-12-14

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "010_drill_description"
down_revision: str | None = "009_subscription_billing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add optional description for Diagram op-1 drills."""
    op.add_column(
        "drills",
        sa.Column("description", sa.String(length=500), nullable=True),
    )


def downgrade() -> None:
    """Remove drill description."""
    op.drop_column("drills", "description")