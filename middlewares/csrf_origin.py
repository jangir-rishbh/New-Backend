import os
from urllib.parse import urlparse
from django.http import JsonResponse
from config.origins import is_allowed_origin

class CsrfOriginMiddleware:
    """
    CSRF Defense: Validates Origin or Referer header on sensitive cookie-authenticated endpoints.
    Protects /api/auth/refresh and /api/auth/logout against unauthorized cross-site invocations.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        sensitive_paths = ("/api/auth/refresh", "/api/auth/logout")
        normalized_path = request.path.rstrip("/")

        if normalized_path in sensitive_paths and request.method in ("POST", "PUT", "DELETE", "PATCH"):
            raw_origin = request.headers.get("Origin") or request.headers.get("origin")
            raw_referer = request.headers.get("Referer") or request.headers.get("referer")

            request_origin = raw_origin
            if not request_origin and raw_referer:
                try:
                    parsed = urlparse(raw_referer)
                    request_origin = f"{parsed.scheme}://{parsed.netloc}"
                except Exception:
                    request_origin = None

            is_prod = not os.getenv("DEBUG", "True").lower() in ("true", "1")

            if not request_origin:
                if is_prod:
                    return JsonResponse({
                        "success": False,
                        "message": "Forbidden: Origin or Referer header is required for state-changing authentication requests."
                    }, status=403)
                # In local dev / tests, allow without Origin
                return self.get_response(request)

            if not is_allowed_origin(request_origin):
                return JsonResponse({
                    "success": False,
                    "message": "Forbidden: Cross-site request rejected (untrusted origin)."
                }, status=403)

        return self.get_response(request)

