#!/usr/bin/env python3
"""Run one trial subscription expiration pass (manual verification)."""

import asyncio
import sys

from app.services.trial_subscription_expire_service import (
    run_trial_subscription_expire_job,
)


async def main() -> int:
    """Execute the job once and print results."""
    result = await run_trial_subscription_expire_job()
    print(f"Expired {result.expired_count} trial subscription(s)")
    for item in result.items:
        print(f" - {item.subscription_id} -> {item.status} (expiry {item.expiry_date})")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))