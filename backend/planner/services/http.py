"""One shared, connection-pooled client for the third-party map services."""

import requests
from django.conf import settings

from .errors import UpstreamUnavailable

session = requests.Session()


def get_json(url: str, params: dict) -> dict | list:
    """GET with a timeout and one retry on connection errors or 5xx responses."""
    for _attempt in range(2):
        try:
            response = session.get(
                url,
                params=params,
                headers={"User-Agent": settings.HTTP_USER_AGENT},
                timeout=settings.HTTP_TIMEOUT_SECONDS,
            )
        except requests.RequestException:
            continue
        if response.status_code >= 500:
            continue
        # OSRM reports "no route" as HTTP 400 with a JSON body, so let it through.
        if response.status_code not in (200, 400):
            break
        try:
            return response.json()
        except ValueError:
            break
    raise UpstreamUnavailable("The map service is unavailable. Please try again shortly.")
