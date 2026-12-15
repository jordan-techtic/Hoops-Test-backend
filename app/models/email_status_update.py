"""Email delivery status records from SendGrid."""

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class EmailStatusUpdate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks SendGrid email delivery status updates."""

    __tablename__ = "email_status_updates"
    __table_args__ = (
        Index("ix_email_status_updates_email_created_at", "email", "created_at"),
    )

    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    event: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="webhook")