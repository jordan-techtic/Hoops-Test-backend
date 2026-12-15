"""Rate limiting configuration using slowapi."""

from slowapi import Limiter
from slowapi.util import get_remote_address


def create_limiter() -> Limiter:
    """Create the application rate limiter keyed by client address."""
    return Limiter(key_func=get_remote_address, default_limits=["200/minute"])