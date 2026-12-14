"""Unit tests for drill request validation."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.drill import DrillCreateRequest, DrillUpdateRequest


def test_create_drill_valid_with_name() -> None:
    """Accepts Diagram op-1 payload with name and description."""
    body = DrillCreateRequest(
        name="Fast Break Drill",
        description="A drill focusing on fast break scenarios.",
    )
    assert body.name == "Fast Break Drill"


def test_create_drill_legacy_drill_name_alias() -> None:
    """Accepts legacy drill_name key as alias for name."""
    body = DrillCreateRequest.model_validate(
        {
            "drill_name": "Fast Break",
            "court_settings": {"court_type": "hardwood", "dimensions": "full"},
            "player_positions": [{"player_id": str(uuid4()), "position": "guard"}],
        },
    )
    assert body.name == "Fast Break"


def test_create_drill_invalid_court_type() -> None:
    """Rejects unknown court_type."""
    with pytest.raises(ValidationError):
        DrillCreateRequest(
            name="Fast Break",
            court_settings={"court_type": "grass", "dimensions": "full"},
        )


def test_create_drill_empty_positions_allowed() -> None:
    """Allows creating a drill before markers are placed."""
    body = DrillCreateRequest(name="Fast Break")
    assert body.player_positions == []


def test_create_drill_player_marker_and_radial_action() -> None:
    """Validates player positions and radial menu action."""
    body = DrillCreateRequest(
        name="Half Court",
        player_positions=[
            {
                "player_id": uuid4(),
                "position": "guard",
                "x": 0.5,
                "y": 0.3,
                "radial_action": "draw_path",
            },
        ],
        diagram_view={"zoom_level": 1.5, "full_view": True},
    )
    assert body.player_positions[0].radial_action == "draw_path"


def test_create_drill_invalid_radial_action() -> None:
    """Rejects unknown radial menu actions."""
    with pytest.raises(ValidationError):
        DrillCreateRequest(
            name="Fast Break",
            player_positions=[
                {
                    "player_id": uuid4(),
                    "position": "guard",
                    "radial_action": "dunk",
                },
            ],
        )


def test_update_requires_name() -> None:
    """Update body requires name."""
    with pytest.raises(ValidationError):
        DrillUpdateRequest()


def test_update_accepts_name_and_description() -> None:
    """Update with ticket fields."""
    body = DrillUpdateRequest(
        name="Updated Drill",
        description="Updated summary",
    )
    assert body.name == "Updated Drill"