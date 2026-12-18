import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.exceptions import APIException, ErrorDetail
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def _as_text(value) -> str:
    if isinstance(value, list | tuple):
        return " ".join(_as_text(item) for item in value)
    return str(value)


def _error_code(exc: APIException) -> str:
    detail = exc.detail
    if isinstance(detail, dict) and "code" in detail:
        return _as_text(detail["code"])
    if isinstance(detail, ErrorDetail) and detail.code:
        return str(detail.code)
    code = getattr(exc, "default_code", None)
    if code:
        return str(code)
    return "error"


def _error_detail(exc: APIException) -> str:
    detail = exc.detail
    if isinstance(detail, list):
        return _as_text(detail)
    if isinstance(detail, dict):
        if "detail" in detail:
            # Structured errors such as Simple JWT's {"detail": ..., "code": ..., "messages": ...}
            return _as_text(detail["detail"])
        messages = []
        for field, errors in detail.items():
            messages.append(f"{field}: {_as_text(errors)}")
        return " ".join(messages)
    return str(detail)


def api_exception_handler(exc, context):
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = exception_handler(exc, context)

    if response is not None:
        if isinstance(exc, APIException):
            response.data = {
                "detail": _error_detail(exc),
                "code": _error_code(exc),
            }
        elif isinstance(response.data, dict) and "detail" not in response.data:
            response.data = {
                "detail": str(response.data),
                "code": "error",
            }
        return response

    view = context.get("view")
    logger.exception(
        "Unhandled exception in %s",
        type(view).__name__ if view is not None else "unknown view",
    )
    return Response(
        {"detail": "An unexpected error occurred.", "code": "server_error"},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
