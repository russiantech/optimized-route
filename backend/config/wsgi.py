import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()

# Pick the station strategy and load data at boot, not on the first request.
from planner.services import stations  # noqa: E402

stations.warm_up()
