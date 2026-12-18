import logging

import pytest

import testing_postgres

logger = logging.getLogger("api.tests")

# The throwaway PostgreSQL server (if any) and the temporary MEDIA_ROOT are set up by
# config.test_settings, which pytest loads via DJANGO_SETTINGS_MODULE in pyproject.toml.


def pytest_unconfigure(config):
    testing_postgres.stop_ephemeral_postgres()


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
