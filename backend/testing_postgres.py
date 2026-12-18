"""Ephemeral PostgreSQL for local test runs when backend/.env is absent."""

from __future__ import annotations

import atexit
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
_ephemeral_postgresql = None


def env_file_present() -> bool:
    return (BASE_DIR / ".env").is_file()


def start_ephemeral_postgres_if_needed() -> None:
    global _ephemeral_postgresql
    if env_file_present():
        return
    if _ephemeral_postgresql is not None:
        return

    import testing.postgresql

    _ephemeral_postgresql = testing.postgresql.Postgresql()
    dsn = _ephemeral_postgresql.dsn()
    os.environ.setdefault(
        "SECRET_KEY",
        "pytest-ephemeral-postgres-secret-key-not-for-production-use",
    )
    os.environ.setdefault("DEBUG", "True")
    os.environ["DATABASE_HOST"] = dsn["host"]
    os.environ["DATABASE_PORT"] = str(dsn["port"])
    os.environ["DATABASE_NAME"] = dsn["database"]
    os.environ["DATABASE_USER"] = dsn["user"]
    os.environ["DATABASE_PASSWORD"] = ""


def stop_ephemeral_postgres() -> None:
    global _ephemeral_postgresql
    if _ephemeral_postgresql is not None:
        _ephemeral_postgresql.stop()
        _ephemeral_postgresql = None


def configure_django_database_from_ephemeral() -> None:
    if env_file_present() or _ephemeral_postgresql is None:
        return

    from django.conf import settings

    dsn = _ephemeral_postgresql.dsn()
    settings.DATABASES["default"].update(
        {
            "HOST": dsn["host"],
            "PORT": dsn["port"],
            "NAME": dsn["database"],
            "USER": dsn["user"],
            "PASSWORD": "",
        }
    )


atexit.register(stop_ephemeral_postgres)