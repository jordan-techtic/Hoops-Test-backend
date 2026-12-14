#!/usr/bin/env python3
"""Verify centralized logging connectivity and optional query visibility."""

import sys

from app.core.logging import setup_logging
from app.services.centralized_logging_service import get_centralized_logging_service


def main() -> int:
    """
    Post probe logs for FastAPI and mobile sources and optionally query results.

    Returns:
        Exit code 0 on success, 1 on failure.
    """
    setup_logging()
    service = get_centralized_logging_service()
    if not service.is_enabled:
        print(
            "Centralized logging is disabled or LOGGING_ENDPOINT is not set.",
            file=sys.stderr,
        )
        return 1

    fastapi_ok = service.verify_connectivity()
    mobile_sample = service.build_log_entry(
        level="INFO",
        message="Mobile client logging probe",
        source="mobile",
        metadata={"event": "logging_probe", "client": "mobile-ios"},
    )
    mobile_ok = service.forward_mobile_logs([mobile_sample])
    service.flush()

    if not (fastapi_ok and mobile_ok):
        print(
            "Centralized logging delivery failed for one or more sources.",
            file=sys.stderr,
        )
        return 1

    if service.verify_recent_logs_present(sources=["fastapi", "mobile"]):
        print("Centralized logging verification: OK (delivery and/or query)")
        return 0

    print(
        "Logs delivered but query verification did not return recent entries. "
        "Set LOGGING_QUERY_ENDPOINT for full query checks.",
        file=sys.stderr,
    )
    return 0 if fastapi_ok and mobile_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())