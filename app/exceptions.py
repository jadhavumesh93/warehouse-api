from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotFound,
    NotAuthenticated,
    PermissionDenied,
    ValidationError,
)
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Normalise every DRF error to {"error": <code>, "detail": <message>}.

    Our own views already return this envelope directly; this handler covers
    exceptions raised by DRF itself (authentication, permissions, 404s,
    validation) and by any uncaught APIException.
    """
    response = exception_handler(exc, context)
    if response is None:
        # Unhandled exception → 500. Do not leak the traceback.
        return None

    # Already in our envelope? Leave it alone.
    if isinstance(response.data, dict) and "error" in response.data and "detail" in response.data:
        return response

    code = _code_for(exc)
    detail = _detail_from(response.data)
    response.data = {"error": code, "detail": detail}
    return response


def _code_for(exc) -> str:
    if isinstance(exc, NotAuthenticated):
        return "not_authenticated"
    if isinstance(exc, AuthenticationFailed):
        # SimpleJWT raises InvalidToken (a subclass) for expired/tampered tokens.
        # Its message says "invalid or expired"; we use a single code because
        # SimpleJWT doesn't distinguish.
        return "token_invalid"
    if isinstance(exc, PermissionDenied):
        return "forbidden"
    if isinstance(exc, NotFound):
        return "not_found"
    if isinstance(exc, ValidationError):
        return "validation_error"
    if isinstance(exc, APIException) and getattr(exc, "default_code", None):
        return exc.default_code
    return "error"


def _detail_from(data) -> str:
    if isinstance(data, dict):
        if "detail" in data:
            value = data["detail"]
            return str(value[0] if isinstance(value, list) and value else value)
        for field, value in data.items():
            first = value[0] if isinstance(value, list) and value else value
            return f"{field}: {first}"
    if isinstance(data, list) and data:
        return str(data[0])
    return str(data)