from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Wrap DRF's default errors in our {"error", "detail"} format.

    Our views return the right shape directly, so this only fires for errors
    raised by DRF itself (auth, permissions, 404s, serializer validation).
    """
    response = exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(response.data, dict) and "error" in response.data:
        return response

    if isinstance(exc, NotAuthenticated):
        code = "not_authenticated"
    elif isinstance(exc, AuthenticationFailed):
        code = "token_invalid"
    elif isinstance(exc, PermissionDenied):
        code = "forbidden"
    elif isinstance(exc, NotFound):
        code = "not_found"
    elif isinstance(exc, ValidationError):
        code = "validation_error"
    else:
        code = "error"

    data = response.data
    detail = ""
    if isinstance(data, dict) and "detail" in data:
        v = data["detail"]
        detail = str(v[0] if isinstance(v, list) and v else v)
    elif isinstance(data, dict) and data:
        k = next(iter(data))
        v = data[k]
        detail = f"{k}: {v[0] if isinstance(v, list) and v else v}"
    else:
        detail = str(data)

    response.data = {"error": code, "detail": detail}
    return response