from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    """Turn model-level ValidationErrors into 400s and always expose a `detail` message."""
    if isinstance(exc, DjangoValidationError):
        detail = exc.message_dict if hasattr(exc, "error_dict") else {"detail": exc.messages}
        exc = serializers.ValidationError(detail)

    response = exception_handler(exc, context)
    if response is not None and isinstance(response.data, dict) and "detail" not in response.data:
        # Surface the first field error as a human-readable summary for the UI.
        for field, errors in response.data.items():
            message = errors[0] if isinstance(errors, list) and errors else errors
            if isinstance(message, (dict, list)):
                continue
            prefix = "" if field in ("non_field_errors", "detail") else f"{field.replace('_', ' ').capitalize()}: "
            response.data["detail"] = f"{prefix}{message}"
            break
    elif response is not None and isinstance(response.data, list) and response.data:
        response.data = {"detail": str(response.data[0]), "errors": response.data}
    return response
