from rest_framework import permissions, exceptions
from django_ratelimit.core import is_ratelimited
from django_ratelimit.exceptions import Ratelimited
from db.models import AdminUser
from utils.jwt_utils import verify_access_token, extract_bearer_token

class IsAdminUserStrict(permissions.BasePermission):
    """
    Enforces verified server-side admin authorization.
    Performs real-time database check on `admin_users` table to guarantee that
    revoked administrators cannot execute admin APIs even with an unexpired token.
    Guarded against brute-force attacks via Redis-backed rate limiting.
    """
    def has_permission(self, request, view):
        # Brute-force & DDoS rate limiting for Admin routes (60 req/min per IP)
        if is_ratelimited(request=request, group="admin_api_strict", key="ip", rate="60/m", increment=True):
            raise Ratelimited()

        user = request.user

        # If authenticate was not run prior, extract Bearer token here
        if not user:
            auth_header = request.headers.get("Authorization") or request.headers.get("authorization")
            token = extract_bearer_token(auth_header)
            if not token:
                raise exceptions.AuthenticationFailed({
                    "code": "TOKEN_MISSING",
                    "message": "Authentication required: Please provide an admin Bearer token."
                })
            result = verify_access_token(token)
            if not result["valid"]:
                code = "TOKEN_EXPIRED" if result.get("expired") else "TOKEN_INVALID"
                msg = "Admin token expired. Please refresh session." if result.get("expired") else "Invalid admin token."
                raise exceptions.AuthenticationFailed({"code": code, "message": msg})

            from db.models import Profile
            payload = result["payload"]
            user_id = payload.get("userId") or payload.get("sub")
            user = Profile.objects.filter(id=user_id, status="active").first()
            if not user:
                raise exceptions.AuthenticationFailed({"code": "USER_NOT_FOUND", "message": "User not found."})
            user.is_admin_flag = bool(payload.get("isAdmin") or payload.get("role") in ("admin", "super_admin"))
            user.jwt_payload = payload
            request.user = user

        if not getattr(user, "is_admin_flag", False) and getattr(user, "role", "") not in ("admin", "super_admin"):
            raise exceptions.PermissionDenied({
                "success": False,
                "message": "Access denied: Administrator privileges required."
            })

        # Real-time database check
        admin_entry = AdminUser.objects.filter(user_id=user.id).first()
        if not admin_entry:
            raise exceptions.PermissionDenied({
                "success": False,
                "message": "Forbidden: Account is not registered in the administrators registry."
            })

        request.admin = admin_entry
        return True

class IsSuperAdminStrict(permissions.BasePermission):
    """Enforces Super Admin privilege only."""
    def has_permission(self, request, view):
        if not IsAdminUserStrict().has_permission(request, view):
            return False
        admin = getattr(request, "admin", None)
        if not admin or not (admin.is_super_admin or getattr(request.user, "role", "") == "super_admin"):
            raise exceptions.PermissionDenied({
                "success": False,
                "message": "Access denied: Super Administrator privileges required."
            })
        return True

