"""Unit tests for validation error formatting."""

from app.exceptions.http import format_validation_errors


def test_format_validation_errors_maps_fields() -> None:
    """Validation errors expose field paths and messages."""
    raw = [
        {
            "loc": ("body", "email"),
            "msg": "value is not a valid email address",
            "type": "value_error",
        }
    ]
    formatted = format_validation_errors(raw)
    assert formatted[0]["field"] == "email"
    assert "email" in formatted[0]["message"]