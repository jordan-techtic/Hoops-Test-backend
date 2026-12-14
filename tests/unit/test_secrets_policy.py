"""Unit tests for secrets access policies."""

from app.core.secrets_policy import identity_may_access_secret


def test_hoops_api_may_read_stripe() -> None:
    """Primary service identity can access payment secrets."""
    assert identity_may_access_secret("hoops-api", "STRIPE_API_KEY") is True


def test_unauthorized_identity_denied() -> None:
    """Explicitly denied identities cannot read secrets."""
    assert identity_may_access_secret("unauthorized", "JWT_SECRET") is False


def test_logging_agent_limited_scope() -> None:
    """Secondary identities only access configured secrets."""
    assert identity_may_access_secret("logging-agent", "LOGGING_API_KEY") is True
    assert identity_may_access_secret("logging-agent", "STRIPE_API_KEY") is False