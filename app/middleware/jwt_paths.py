"""Public route definitions for JWT middleware."""

PUBLIC_PATH_PREFIXES: tuple[str, ...] = (
    "/api/v1/health",
    "/docs",
    "/redoc",
    "/openapi.json",
)


def is_public_path(path: str) -> bool:
    """
    Return True if the path does not require JWT validation at the edge.

    Args:
        path: Request URL path.

    Returns:
        Whether the path is public.
    """
    return any(path == prefix or path.startswith(f"{prefix}/") for prefix in PUBLIC_PATH_PREFIXES)