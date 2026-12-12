"""Guards against platform differences that CI on Linux alone would miss."""

import os
import subprocess
import sys

from django.conf import settings


def test_data_files_load_without_a_utf8_locale():
    """Windows defaults to cp1252; every text file must name its encoding."""
    script = (
        "import django; django.setup()\n"
        "from planner import gazetteer\n"
        "assert gazetteer.find_city('Dallas', 'TX') and gazetteer.zips()\n"
    )
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.test_settings",
        "LC_ALL": "C",
        "PYTHONUTF8": "0",
        "PYTHONCOERCECLOCALE": "0",
    }
    result = subprocess.run(
        [sys.executable, "-c", script], cwd=settings.BASE_DIR, env=env,
        capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr[-600:]
