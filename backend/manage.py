#!/usr/bin/env python
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    # Local commands work with no setup, but only against the local SQLite file.
    # Pointing DATABASE_URL at a real database requires an explicit SECRET_KEY,
    # so a stray command can never run a hosted database in debug mode.
    if not os.environ.get("DATABASE_URL"):
        os.environ.setdefault("DEBUG", "true")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)
