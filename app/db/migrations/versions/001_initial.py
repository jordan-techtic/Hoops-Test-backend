"""Initial migration

Revision ID: 001_initial
Revises:
Create Date: 2026-12-14

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Apply initial schema baseline (no domain tables yet)."""


def downgrade() -> None:
    """Revert initial migration."""
