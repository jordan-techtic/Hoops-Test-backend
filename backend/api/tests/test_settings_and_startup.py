"""Startup configuration: SECRET_KEY safety and when the throwaway Postgres may start."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.core import management

import manage
import testing_postgres

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _import_base_settings(**env_overrides: str) -> subprocess.CompletedProcess:
    env = {**os.environ, **env_overrides}
    env.pop("DJANGO_SETTINGS_MODULE", None)
    return subprocess.run(
        [sys.executable, "-c", "import config.settings.base as s; print(s.SECRET_KEY)"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_missing_secret_key_fails_when_debug_is_false():
    result = _import_base_settings(SECRET_KEY="", DEBUG="False")

    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr
    assert "SECRET_KEY is not set" in result.stderr


def test_missing_secret_key_uses_dev_default_when_debug_is_true():
    result = _import_base_settings(SECRET_KEY="", DEBUG="True")

    assert result.returncode == 0, result.stderr
    assert "django-insecure" in result.stdout


def test_explicit_secret_key_is_used():
    result = _import_base_settings(SECRET_KEY="explicit-key-for-test", DEBUG="False")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "explicit-key-for-test"


@pytest.fixture
def no_database_env(monkeypatch, tmp_path):
    for key in list(os.environ):
        if key.startswith("DATABASE_"):
            monkeypatch.delenv(key)
    monkeypatch.setattr(testing_postgres, "BASE_DIR", tmp_path)
    return tmp_path


def test_database_configured_detects_env_and_env_file(no_database_env, monkeypatch):
    assert testing_postgres.database_configured() is False

    (no_database_env / ".env").write_text("DEBUG=True\nDATABASE_NAME=real\n")
    assert testing_postgres.database_configured() is True

    (no_database_env / ".env").unlink()
    monkeypatch.setenv("DATABASE_HOST", "db.internal")
    assert testing_postgres.database_configured() is True


def test_ephemeral_postgres_never_overrides_real_database_env(monkeypatch):
    monkeypatch.setattr(testing_postgres, "_ephemeral_postgresql", None)
    monkeypatch.setenv("DATABASE_HOST", "db.internal")
    monkeypatch.setenv("DEBUG", "False")

    assert testing_postgres.start_ephemeral_postgres_if_needed() is False
    assert os.environ["DATABASE_HOST"] == "db.internal"
    assert os.environ["DEBUG"] == "False"


@pytest.mark.parametrize(
    ("opt_in", "expected_calls"),
    [(None, 0), ("0", 0), ("1", 1)],
)
def test_manage_py_starts_ephemeral_postgres_only_on_opt_in(
    monkeypatch, opt_in, expected_calls
):
    calls = []
    monkeypatch.setattr(
        testing_postgres, "start_ephemeral_postgres_if_needed", lambda: calls.append(1)
    )
    monkeypatch.setattr(management, "execute_from_command_line", lambda argv: None)
    monkeypatch.setattr(sys, "argv", ["manage.py", "check"])
    if opt_in is None:
        monkeypatch.delenv(testing_postgres.OPT_IN_ENV_VAR, raising=False)
    else:
        monkeypatch.setenv(testing_postgres.OPT_IN_ENV_VAR, opt_in)

    manage.main()

    assert len(calls) == expected_calls
