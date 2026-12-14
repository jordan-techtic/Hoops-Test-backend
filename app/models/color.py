"""ORM model for diagram color options."""

import uuid

from sqlalchemy import String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DiagramColor(Base):
    """Persisted diagram color option for drill building."""

    __tablename__ = "colors"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    color_name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    color_value: Mapped[str] = mapped_column(String(7), nullable=False)