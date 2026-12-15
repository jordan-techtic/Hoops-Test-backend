"""Initial migration (empty schema baseline).

Revision ID: 20241215_0001
Revises:
Create Date: 2024-12-15

"""

from typing import Sequence, Union

# revision identifiers, used by Alembic.
revision: str = "20241215_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Apply baseline revision; domain tables added in feature migrations."""
    pass


def downgrade() -> None:
    """Revert baseline revision."""
    pass