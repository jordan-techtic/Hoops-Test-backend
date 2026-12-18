import logging

import pytest

import testing_postgres

logger = logging.getLogger("api.tests")

testing_postgres.start_ephemeral_postgres_if_needed()


def pytest_load_initial_conftests(early_config, parser, args):
    testing_postgres.start_ephemeral_postgres_if_needed()


@pytest.fixture(scope="session", autouse=True)
def django_db_modify_db_settings():
    testing_postgres.start_ephemeral_postgres_if_needed()
    testing_postgres.configure_django_database_from_ephemeral()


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