"""Unit tests for shared validation dependencies."""

import pytest
from pydantic import ValidationError

from app.dependencies.validation import PaginationParams


def test_pagination_defaults() -> None:
    """Default pagination uses page 1 and limit 20."""
    params = PaginationParams()
    assert params.page == 1
    assert params.limit == 20


def test_pagination_limit_max_enforced() -> None:
    """Limits above 100 are rejected by validation."""
    with pytest.raises(ValidationError):
        PaginationParams(page=1, limit=101)


def test_pagination_invalid_page_rejected() -> None:
    """Page must be at least 1."""
    with pytest.raises(ValidationError):
        PaginationParams(page=0, limit=20)