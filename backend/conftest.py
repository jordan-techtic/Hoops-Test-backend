import logging
import os
from pathlib import Path

import pytest

BASE_DIR = Path(__file__).resolve().parent
_ephemeral_postgresql = None


def _start_ephemeral_postgres_if_needed() -> None:
    global _ephemeral_postgresql
    env_file = BASE_DIR / ".env"
    if env_file.is_file():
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


logger = logging.getLogger("api.tests")

_start_ephemeral_postgres_if_needed()


def pytest_load_initial_conftests(early_config, parser, args):
    _start_ephemeral_postgres_if_needed()


@pytest.fixture(scope="session", autouse=True)
def django_db_modify_db_settings():
    env_file = BASE_DIR / ".env"
    if env_file.is_file():
        return
    _start_ephemeral_postgres_if_needed()
    if _ephemeral_postgresql is None:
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


def pytest_unconfigure(config):
    global _ephemeral_postgresql
    if _ephemeral_postgresql is not None:
        _ephemeral_postgresql.stop()
        _ephemeral_postgresql = None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        logger.error("Test failed: %s\n%s", item.nodeid, report.longreprtext)


@pytest.fixture(autouse=True)
def _django_db_mark(request):
    if request.node.get_closest_marker("django_db"):
        return
    fixturenames = set(getattr(request.node, "fixturenames", ()))
    if "db" in fixturenames or "django_db_setup" in fixturenames:
        request.node.add_marker(pytest.mark.django_db)