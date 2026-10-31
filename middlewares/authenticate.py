from rest_framework import authentication, exceptions, permissions
from utils.jwt_utils import verify_access_token, extract_bearer_token
from db.models import Profile

class CustomJWTAuthentication(authentication.BaseAuthentication):
    """
    DRF Authentication class that verifies signed Bearer JWTs matching Express format.
    """
    def authenticate_header(self, request):
        return "Bearer"

    def authenticate(self, request):
        auth_header = (
            request.headers.get("Authorization")
            or request.headers.get("authorization")
            or request.META.get("HTTP_AUTHORIZATION")
            or request.META.get("Authorization")
        )
        token = extract_bearer_token(auth_header)

        if not token:
            return None  # Anonymous user

        result = verify_access_token(token)
        if not result["valid"]:
            code = "TOKEN_EXPIRED" if result.get("expired") else "TOKEN_INVALID"
            msg = "Access token has expired. Please refresh your session." if result.get("expired") else "Invalid access token."
            raise exceptions.AuthenticationFailed({"code": code, "message": msg})

        payload = result["payload"]
        user_id = payload.get("userId") or payload.get("sub")

        user = Profile.objects.filter(id=user_id).first()
        if not user or (user.status and user.status.lower() not in ("active", "1", "true")):
            raise exceptions.AuthenticationFailed({"code": "USER_NOT_FOUND", "message": "User account inactive or not found."})

        # Attach claims
        user.is_admin_flag = bool(payload.get("isAdmin") or payload.get("role") in ("admin", "super_admin"))
        user.jwt_payload = payload

        return (user, token)

class IsAuthenticatedCustom(permissions.BasePermission):
    """
    Enforces authentication and returns exact Express error JSON when token is missing.
    """
    def has_permission(self, request, view):
        auth_header = (
            request.headers.get("Authorization")
            or request.headers.get("authorization")
            or request.META.get("HTTP_AUTHORIZATION")
            or request.META.get("Authorization")
        )
        token = extract_bearer_token(auth_header)

        if not token or not request.user:
            raise exceptions.AuthenticationFailed({
                "code": "TOKEN_MISSING",
                "message": "Authentication required: Please provide a valid Bearer token."
            })
        return True

class IsOwnerOrAdmin(permissions.BasePermission):
    """
    Allows access only to the resource owner or an administrator.
    """
    def has_permission(self, request, view):
        if not request.user:
            raise exceptions.AuthenticationFailed({
                "code": "TOKEN_MISSING",
                "message": "Authentication required: Please provide a valid Bearer token."
            })
        return True

    def has_object_permission(self, request, view, obj):
        if getattr(request.user, "is_admin_flag", False):
            return True
        user_id = getattr(obj, "user_id", None) or getattr(obj, "id", None)
        return user_id == request.user.id

