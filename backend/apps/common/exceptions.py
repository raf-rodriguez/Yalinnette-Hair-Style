import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler

logger = logging.getLogger(__name__)


class DomainError(exceptions.APIException):
    """Business-rule violation with a stable machine-readable code."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "domain_error"

    def __init__(self, detail, code=None, status_code=None):
        super().__init__(detail=detail, code=code or self.default_code)
        if status_code:
            self.status_code = status_code
        self.error_code = code or self.default_code


def exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
    response = drf_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error")
        return Response({"detail": "Error interno del servidor.", "code": "server_error"}, status=500)
    if isinstance(exc, DomainError):
        response.data = {"detail": str(exc.detail), "code": exc.error_code}
    elif isinstance(exc, exceptions.APIException) and isinstance(response.data, dict) and "detail" in response.data:
        codes = exc.get_codes()
        response.data["code"] = codes if isinstance(codes, str) else "error"
    return response
