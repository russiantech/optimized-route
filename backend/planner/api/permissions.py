from django.conf import settings
from django.utils.crypto import constant_time_compare
from rest_framework.permissions import BasePermission


class HasAPIKey(BasePermission):
    """Require ``X-API-Key`` when ``API_KEY`` is configured; otherwise open."""

    message = "A valid X-API-Key header is required."

    def has_permission(self, request, view) -> bool:
        return not settings.API_KEY or constant_time_compare(
            request.headers.get("X-API-Key", ""), settings.API_KEY
        )
