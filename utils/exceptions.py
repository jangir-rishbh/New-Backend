from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
from django_ratelimit.exceptions import Ratelimited

def custom_exception_handler(exc, context):
    if isinstance(exc, Ratelimited):
        resp = Response({
            "success": False,
            "code": "RATE_LIMIT_EXCEEDED",
            "message": "Too many requests. Please wait a minute before trying again."
        }, status=status.HTTP_429_TOO_MANY_REQUESTS)
        resp["Retry-After"] = "60"
        return resp

    response = exception_handler(exc, context)

    if response is not None:
        custom_data = {
            "success": False,
            "message": "An error occurred.",
        }

        if isinstance(response.data, dict):
            # If standard DRF detail
            if "detail" in response.data:
                custom_data["message"] = str(response.data["detail"])
            elif "message" in response.data:
                custom_data["message"] = str(response.data["message"])
            else:
                # First field error message
                first_key = next(iter(response.data))
                val = response.data[first_key]
                if isinstance(val, list) and len(val) > 0:
                    custom_data["message"] = f"{first_key}: {val[0]}"
                else:
                    custom_data["message"] = f"{first_key}: {val}"

            # Preserve any special codes (e.g. TOKEN_EXPIRED, TOKEN_INVALID, etc.)
            for k, v in response.data.items():
                if k not in ("detail", "message"):
                    custom_data[k] = v

        elif isinstance(response.data, list) and len(response.data) > 0:
            custom_data["message"] = str(response.data[0])

        response.data = custom_data

    return response

