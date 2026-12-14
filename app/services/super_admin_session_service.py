"""Super Admin session validation and renewal."""

from jose import JWTError

from app.core.security import (
    TokenPayload,
    decode_token,
    refresh_access_token,
    token_expires_in_seconds,
)
from app.dependencies.rbac import SUPER_ADMIN_ROLE
from app.exceptions.http import ForbiddenException, UnauthorizedException
from app.schemas.session import SessionData


class SuperAdminSessionService:
    """Check and renew Super Admin JWT sessions."""

    def get_session_from_access_token(self, access_token: str) -> SessionData:
        """
        Validate an access token and return session metadata.

        Args:
            access_token: Bearer access JWT.

        Returns:
            Session payload with token and expiry.

        Raises:
            UnauthorizedException: When token is invalid or expired.
            ForbiddenException: When caller is not a Super Admin.
        """
        try:
            payload = decode_token(access_token)
        except JWTError as exc:
            raise UnauthorizedException("Invalid or expired token") from exc

        if payload.token_type != "access":
            raise UnauthorizedException("Invalid or expired token")
        if payload.role != SUPER_ADMIN_ROLE:
            raise ForbiddenException("Super Admin access required")

        expires_in = token_expires_in_seconds(payload)
        if expires_in <= 0:
            raise UnauthorizedException("Session has expired")

        return SessionData(
            token=access_token,
            expires_in=expires_in,
            description="Super Admin session is active",
            status="active",
            link="/super-admin/dashboard",
        )

    def renew_session(self, refresh_token: str) -> SessionData:
        """
        Issue a new access token from a Super Admin refresh token.

        Args:
            refresh_token: Refresh JWT from the client.

        Returns:
            Session payload with new access token.

        Raises:
            UnauthorizedException: When refresh token is invalid.
            ForbiddenException: When refresh token is not for a Super Admin.
        """
        try:
            payload = decode_token(refresh_token)
        except JWTError as exc:
            raise UnauthorizedException("Invalid or expired token") from exc

        if payload.token_type != "refresh":
            raise UnauthorizedException("Invalid or expired token")
        if payload.role != SUPER_ADMIN_ROLE:
            raise ForbiddenException("Super Admin access required")

        try:
            new_access, expires_in = refresh_access_token(refresh_token)
        except JWTError as exc:
            raise UnauthorizedException("Invalid or expired token") from exc

        return SessionData(
            token=new_access,
            expires_in=expires_in,
            description="Super Admin session renewed successfully",
            status="active",
            link="/super-admin/dashboard",
        )

    @staticmethod
    def session_from_payload(access_token: str, payload: TokenPayload) -> SessionData:
        """Build session data from an already-validated token payload."""
        return SessionData(
            token=access_token,
            expires_in=token_expires_in_seconds(payload),
            description="Super Admin session is active",
            status="active",
            link="/super-admin/dashboard",
        )