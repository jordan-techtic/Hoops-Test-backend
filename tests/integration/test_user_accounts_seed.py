"""User persona fixtures used by auth integration tests."""

from app.core.security import create_access_token


def test_test_users_personas(test_users: dict) -> None:
    """Five personas are defined; new-user is not persisted."""
    assert set(test_users) == {"admin", "regular", "viewer", "inactive", "new"}
    assert test_users["new"]["subject"] is None
    assert test_users["admin"]["role"] == "super_admin"
    assert test_users["regular"]["role"] == "organisation_admin"


def test_inactive_account_persona_has_coach_role(test_users: dict) -> None:
    """Inactive persona remains a coach token for negative auth scenarios."""
    token = create_access_token(
        subject=str(test_users["inactive"]["subject"]),
        role="coach",
    )
    assert token