"""Add coach contact fields for Super Admin FE.

Revision ID: 20241215_0005
Revises: 30b1b501b0f5
Create Date: 2024-12-15

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20241215_0005"
down_revision: str | None = "30b1b501b0f5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add address and phone fields to coaches."""
    op.add_column(
        "coaches",
        sa.Column("phone_number", sa.String(length=32), nullable=False, server_default=""),
    )
    op.add_column(
        "coaches",
        sa.Column("address", sa.String(length=255), nullable=False, server_default=""),
    )
    op.alter_column("coaches", "phone_number", server_default=None)
    op.alter_column("coaches", "address", server_default=None)


def downgrade() -> None:
    """Remove coach contact fields."""
    op.drop_column("coaches", "address")
    op.drop_column("coaches", "phone_number")