"""Settings for the test suite, so ``pytest`` runs with no environment set up."""

import os

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-never-used-in-production-0123456789")

from .settings import *  # noqa: E402,F403
