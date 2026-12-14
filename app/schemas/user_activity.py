"""Schemas for user activity logging pipeline."""

import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field

UNKNOWN_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000000")


class UserActivityEntry(BaseModel):
    """Buffered activity event pending database persistence."""

    user_id: uuid.UUID = Field(description="User identifier (UUID)")
    action: str = Field(min_length=1, max_length=255, description="Activity label")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When the activity occurred (UTC)",
    )


def subject_to_user_id(subject: str) -> uuid.UUID:
    """
    Map a JWT subject string to a stable UUID for storage.

    Args:
        subject: Token ``sub`` claim.

    Returns:
        Parsed UUID or deterministic UUID derived from the subject.
    """
    try:
        return uuid.UUID(subject)
    except ValueError:
        return uuid.uuid5(uuid.NAMESPACE_URL, f"hoops:user:{subject}")