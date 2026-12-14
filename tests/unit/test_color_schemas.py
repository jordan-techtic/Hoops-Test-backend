"""Unit tests for color request validation."""

import pytest
from pydantic import ValidationError

from app.schemas.color import ColorCreateRequest, ColorUpdateRequest


def test_create_color_valid_hex() -> None:
    """Accepts six-digit hex colors."""
    body = ColorCreateRequest(color_name="Court Blue", color_value="#1E90FF")
    assert body.color_value == "#1E90FF"


def test_create_color_short_hex_normalized() -> None:
    """Expands three-digit hex to six-digit uppercase."""
    body = ColorCreateRequest(color_name="White", color_value="#fff")
    assert body.color_value == "#FFFFFF"


def test_create_color_invalid_hex() -> None:
    """Rejects invalid hex values."""
    with pytest.raises(ValidationError):
        ColorCreateRequest(color_name="Bad", color_value="blue")


def test_update_requires_at_least_one_field() -> None:
    """Empty update body fails validation."""
    with pytest.raises(ValidationError):
        ColorUpdateRequest()