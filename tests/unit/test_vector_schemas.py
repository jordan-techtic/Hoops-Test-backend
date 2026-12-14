"""Unit tests for vector Pydantic schemas."""

import pytest
from pydantic import ValidationError

from app.schemas.vector import VectorCreateRequest, VectorDataSchema


def test_vector_data_requires_positive_radius() -> None:
    """Basket radius must be positive."""
    with pytest.raises(ValidationError):
        VectorDataSchema(
            lines=[],
            baskets=[{"position": [1, 1], "radius": 0}],
        )


def test_create_request_accepts_valid_payload() -> None:
    """Valid nested vector payload parses."""
    body = VectorCreateRequest(
        vector_data={
            "lines": [{"start": [0, 0], "end": [1, 1]}],
            "baskets": [{"position": [2, 2], "radius": 1.5}],
        },
        description="Court",
    )
    assert body.vector_data.lines[0].start == [0.0, 0.0]