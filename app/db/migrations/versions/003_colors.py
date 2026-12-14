"""colors table

Revision ID: 003_colors
Revises: 002_vectors
Create Date: 2026-12-14

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "003_colors"
down_revision: Union[str, None] = "002_vectors"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create colors table for diagram color options."""
    op.create_table(
        "colors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("color_name", sa.String(length=50), nullable=False),
        sa.Column("color_value", sa.String(length=7), nullable=False),
    )
    op.create_index("ix_colors_color_name", "colors", ["color_name"], unique=True)


def downgrade() -> None:
    """Drop colors table."""
    op.drop_index("ix_colors_color_name", table_name="colors")
    op.drop_table("colors")