"""Access policies controlling which identities may read managed secrets."""

from app.core.secret_names import ALL_MANAGED_SECRETS

# Service identities and their allowed secret names.
SECRET_ACCESS_POLICY: dict[str, frozenset[str]] = {
    "hoops-api": ALL_MANAGED_SECRETS,
    "billing-worker": frozenset(
        {
            "STRIPE_API_KEY",
            "SENDGRID_API_KEY",
            "DATABASE_URL",
        }
    ),
    "logging-agent": frozenset({"LOGGING_API_KEY"}),
}

# Identities that must never retrieve secrets (used for verification tests).
DENIED_IDENTITIES: frozenset[str] = frozenset({"unauthorized", "public"})


def identity_may_access_secret(identity: str, secret_name: str) -> bool:
    """
    Return whether an identity is permitted to read a secret.

    Args:
        identity: Caller service identity.
        secret_name: Managed secret identifier.

    Returns:
        True when access is allowed by policy.
    """
    if identity in DENIED_IDENTITIES:
        return False
    allowed = SECRET_ACCESS_POLICY.get(identity, frozenset())
    return secret_name in allowed