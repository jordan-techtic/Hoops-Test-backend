"""Throwaway PostgreSQL instance for test runs and explicit local opt-in.

The instance is started only:

* by the test settings (``config.test_settings``), used by pytest and ``manage.py test``;
* by ``manage.py`` when ``USE_EPHEMERAL_POSTGRES=1`` is set.

It is never started when a database is already configured, i.e. when any ``DATABASE_*``
variable is set in the environment or in ``backend/.env``. It only sets ``DATABASE_*``
variables (which were absent) and never touches ``DEBUG`` or ``SECRET_KEY``.
"""

from __future__ import annotations

import atexit
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OPT_IN_ENV_VAR = "USE_EPHEMERAL_POSTGRES"
_ephemeral_postgresql = None


def ephemeral_opt_in() -> bool:
    return os.environ.get(OPT_IN_ENV_VAR, "").strip().lower() in {"1", "true", "yes"}


def _env_file_defines_database() -> bool:
    env_file = BASE_DIR / ".env"
    if not env_file.is_file():
        return False
    for line in env_file.read_text().splitlines():
        stripped = line.strip().removeprefix("export ").lstrip()
        if stripped.startswith("DATABASE_"):
            return True
    return False


def database_configured() -> bool:
    """True when real DATABASE_* settings come from the environment or backend/.env."""
    if any(key.startswith("DATABASE_") for key in os.environ):
        return True
    return _env_file_defines_database()


def start_ephemeral_postgres_if_needed() -> bool:
    """Start the throwaway server unless a database is configured. Returns True if running."""
    global _ephemeral_postgresql
    if _ephemeral_postgresql is not None:
        return True
    if database_configured():
        return False

    import testing.postgresql

    _ephemeral_postgresql = testing.postgresql.Postgresql()
    dsn = _ephemeral_postgresql.dsn()
    os.environ["DATABASE_HOST"] = dsn["host"]
    os.environ["DATABASE_PORT"] = str(dsn["port"])
    os.environ["DATABASE_NAME"] = dsn["database"]
    os.environ["DATABASE_USER"] = dsn["user"]
    os.environ["DATABASE_PASSWORD"] = ""
    return True


def stop_ephemeral_postgres() -> None:
    global _ephemeral_postgresql
    if _ephemeral_postgresql is not None:
        _ephemeral_postgresql.stop()
        _ephemeral_postgresql = None


atexit.register(stop_ephemeral_postgres)
