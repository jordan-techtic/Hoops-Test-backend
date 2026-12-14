"""HTTP and application exception utilities."""

from app.exceptions.handlers import register_exception_handlers
from app.exceptions.http import (
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
)

__all__ = [
    "ForbiddenException",
    "NotFoundException",
    "UnauthorizedException",
    "register_exception_handlers",
]