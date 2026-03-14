"""
horilla/test_settings.py

Settings used exclusively by the Django test runner.
Inherits everything from the production settings and overrides:

- DATABASE   : SQLite in-memory (fast, no PostgreSQL needed)
- Scheduler  : BackgroundScheduler stubbed out BEFORE any app module
               imports it, so background threads never start
- zk (pyzk)  : Stubbed out – the biometric ZK hardware library cannot be
               built against Python 3.11 locally; it builds fine in the
               Docker image (Python 3.10 + gcc)
- LOGGING    : Silenced to keep test output clean
- Passwords  : MD5 hasher – drastically speeds up User creation in tests
- Email      : In-memory backend (no real mail sent)
- MEDIA_ROOT : Temp directory (tests don't pollute the real media/ folder)

IMPORTANT: stubs must be installed BEFORE 'from horilla.settings import *'
because that triggers Django's module loading chain which may import the
real libraries at module level (e.g. pms/scheduler.py calls
scheduler.start() on line 47 of the module body).
"""

import sys
import tempfile
from unittest.mock import MagicMock

# ---------------------------------------------------------------------------
# 1. Stub the biometric ZK hardware library (pyzk)
#    biometric/views.py does `from zk import ZK` at module level which is
#    triggered when AppConfig.ready() includes biometric.urls
# ---------------------------------------------------------------------------
sys.modules.setdefault("zk", MagicMock())
sys.modules.setdefault("zk.exception", MagicMock())

# ---------------------------------------------------------------------------
# 2. Stub APScheduler BackgroundScheduler BEFORE any scheduler module is
#    imported.  Several modules (pms/scheduler.py, leave/scheduler.py …)
#    call scheduler.start() at module level.  Replacing the class with a
#    MagicMock makes every .start() / .add_job() call a harmless no-op.
# ---------------------------------------------------------------------------
import apscheduler.schedulers.background as _bgsched  # noqa: E402
_bgsched.BackgroundScheduler = MagicMock

# ---------------------------------------------------------------------------
# 3. Load the main settings (triggers horilla/__init__.py module chain)
# ---------------------------------------------------------------------------
from horilla.settings import *  # noqa: F401, F403, E402

# ---------------------------------------------------------------------------
# 4. Override database → SQLite (temp file; avoids in-memory multi-thread issues)
# ---------------------------------------------------------------------------
import os as _os
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": _os.path.join(tempfile.gettempdir(), "horilla_test.sqlite3"),
        "TEST": {
            "NAME": _os.path.join(tempfile.gettempdir(), "horilla_test_run.sqlite3"),
        },
    }
}

# ---------------------------------------------------------------------------
# 5. Silence all logging during tests
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": True,
    "handlers": {"null": {"class": "logging.NullHandler"}},
    "root": {"handlers": ["null"], "level": "CRITICAL"},
}

# ---------------------------------------------------------------------------
# 6. Faster password hashing (MD5 is fine for test-only users)
# ---------------------------------------------------------------------------
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# ---------------------------------------------------------------------------
# 7. Never send real email during tests
# ---------------------------------------------------------------------------
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# ---------------------------------------------------------------------------
# 8. Isolate media uploads to a temp directory
# ---------------------------------------------------------------------------
MEDIA_ROOT = tempfile.mkdtemp()
