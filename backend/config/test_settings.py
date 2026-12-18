"""Settings for test runs (pytest and ``manage.py test``).

Kept outside ``config.settings`` so the environment can be prepared before the base
settings are evaluated: a test-only SECRET_KEY default, and a throwaway PostgreSQL server
when no ``DATABASE_*`` variables are configured (see ``testing_postgres``).
"""

import atexit
import os
import shutil
import tempfile
from pathlib import Path

import testing_postgres

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-not-for-production-use-0123456789")
testing_postgres.start_ephemeral_postgres_if_needed()

from config.settings.base import *  # noqa: E402,F403

# Uploaded files go to a per-session temporary directory, never into the repository.
MEDIA_ROOT = Path(tempfile.mkdtemp(prefix="hoops-test-media-"))
atexit.register(shutil.rmtree, MEDIA_ROOT, ignore_errors=True)

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
INVITATION_DELIVERY = {"BACKEND": "users.delivery.EmailInvitationDelivery"}

# No shared cache between tests: last_active_at throttling then relies on its database
# condition only, so results do not depend on test order.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}}

# Fast hashing keeps the suite quick; production hashers are configured in base.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
