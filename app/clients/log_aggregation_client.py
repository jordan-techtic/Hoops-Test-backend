"""HTTP client for centralized log aggregation endpoints."""

from typing import Any

import httpx
from loguru import logger

from app.core.config import settings


class LogAggregationClient:
    """
    Posts structured log batches to a centralized logging intake URL.

    Compatible with generic HTTP log collectors (ELK HTTP input, CloudWatch
    via API Gateway, Azure Monitor Data Collector, etc.).
    """

    def __init__(
        self,
        endpoint: str | None = None,
        api_key: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        """
        Initialize the aggregation client.

        Args:
            endpoint: Log intake base URL; defaults to settings.logging_endpoint.
            api_key: Optional bearer/API key for the intake.
            timeout_seconds: HTTP timeout per request.
        """
        self._endpoint = endpoint or settings.logging_endpoint
        self._api_key = api_key or settings.logging_api_key
        self._timeout = timeout_seconds or settings.logging_http_timeout_seconds

    @property
    def is_configured(self) -> bool:
        """Return True when a remote logging endpoint is configured."""
        return bool(self._endpoint)

    def _headers(self) -> dict[str, str]:
        """Build request headers including optional auth."""
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def send_batch(self, entries: list[dict[str, Any]]) -> bool:
        """
        Send a batch of structured log records to the aggregation endpoint.

        Args:
            entries: List of JSON-serializable log dictionaries.

        Returns:
            True if the remote system accepted the batch (2xx).
        """
        if not self._endpoint or not entries:
            return False
        payload = {
            "service": settings.logging_service_name,
            "environment": settings.environment,
            "logs": entries,
        }
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(
                    self._endpoint,
                    json=payload,
                    headers=self._headers(),
                )
            if response.is_success:
                return True
            logger.warning(
                "Centralized logging intake rejected batch status={status}",
                status=response.status_code,
            )
            return False
        except httpx.HTTPError as exc:
            logger.warning(
                "Centralized logging intake unreachable: {error}",
                error=str(exc),
            )
            return False

    def query_recent(
        self,
        *,
        source: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Query recent log entries when a query endpoint is configured.

        Args:
            source: Optional filter by log source (fastapi, mobile).
            limit: Maximum entries to return.

        Returns:
            Parsed log entries or an empty list if query is not configured/fails.
        """
        query_endpoint = settings.logging_query_endpoint
        if not query_endpoint:
            return []
        params: dict[str, Any] = {"limit": limit}
        if source:
            params["source"] = source
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.get(
                    query_endpoint,
                    params=params,
                    headers=self._headers(),
                )
            if not response.is_success:
                return []
            data = response.json()
            if isinstance(data, dict) and isinstance(data.get("logs"), list):
                return data["logs"]
            if isinstance(data, list):
                return data
            return []
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning(
                "Centralized logging query failed: {error}",
                error=str(exc),
            )
            return []