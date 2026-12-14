"""drill description column

Revision ID: 010_drill_description
Revises: 009_subscription_billing
Create Date: 2026-12-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "010_drill_description"
down_revision: Union[str, None] = "009_subscription_billing"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add optional description for Diagram op-1 drills."""
    op.add_column(
        "drills",
        sa.Column("description", sa.String(length=500), nullable=True),
    )


def downgrade() -> None:
    """Remove drill description."""
    op.drop_column("drills", "description")