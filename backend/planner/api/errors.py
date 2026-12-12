"""Every error leaves the API as ``{"error": {"code", "message", "details"}}``."""

from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from planner.services.errors import PlanningError

_CODES = {
    exceptions.ValidationError: "validation_error",
    exceptions.ParseError: "validation_error",
    exceptions.NotAuthenticated: "unauthorized",
    exceptions.PermissionDenied: "unauthorized",
    exceptions.Throttled: "throttled",
}


def _envelope(code: str, message: str, details=None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def exception_handler(exc, context):
    if isinstance(exc, PlanningError):
        return Response(_envelope(exc.code, exc.message, exc.details), status=exc.status)

    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # a bug: let Django log it and return 500

    if isinstance(exc, exceptions.PermissionDenied | exceptions.NotAuthenticated):
        response.status_code = status.HTTP_401_UNAUTHORIZED
    code = _CODES.get(type(exc), "not_found" if response.status_code == 404 else "request_error")
    if isinstance(exc, exceptions.ValidationError):
        response.data = _envelope(code, "Invalid request.", response.data)
    else:
        response.data = _envelope(code, str(response.data.get("detail", "Request failed.")))
    return response
