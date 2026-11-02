import os
import secrets
import hashlib
from datetime import datetime, timezone, timedelta
from django.conf import settings
from db.models import RefreshToken, Profile

CUSTOMER_COOKIE_NAME = "mb_refresh_token"
ADMIN_COOKIE_NAME = "mb_admin_refresh_token"
COOKIE_NAME = CUSTOMER_COOKIE_NAME

REFRESH_TOKEN_DAYS = getattr(settings, "REFRESH_TOKEN_EXPIRES_DAYS", 30)
REFRESH_TTL = timedelta(days=REFRESH_TOKEN_DAYS)
CONCURRENCY_GRACE_SECONDS = 15

def generate_raw_token() -> str:
    return secrets.token_urlsafe(48)

def hash_token(raw_token: str) -> str:
    if not raw_token or not isinstance(raw_token, str):
        return ""
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()

def get_cookie_name(is_admin: bool = False) -> str:
    return ADMIN_COOKIE_NAME if is_admin else CUSTOMER_COOKIE_NAME

def get_cookie_options(is_admin: bool = False):
    is_prod = not getattr(settings, "DEBUG", True)
    return {
        "key": get_cookie_name(is_admin),
        "httponly": True,
        "secure": is_prod,
        "samesite": "None" if is_prod else "Lax",
        "path": "/",
        "max_age": int(REFRESH_TTL.total_seconds()),
    }

def set_refresh_cookie(response, raw_token: str, is_admin: bool = False):
    opts = get_cookie_options(is_admin=is_admin)
    response.set_cookie(
        key=opts["key"],
        value=raw_token,
        max_age=opts["max_age"],
        path=opts["path"],
        secure=opts["secure"],
        httponly=opts["httponly"],
        samesite=opts["samesite"]
    )

def clear_refresh_cookie(response, is_admin: bool = False):
    opts = get_cookie_options(is_admin=is_admin)
    response.delete_cookie(
        key=opts["key"],
        path=opts["path"],
        samesite=opts["samesite"]
    )

def create_refresh_session(user_id: int, ip: str = None, user_agent: str = None):
    if not user_id:
        raise ValueError("user_id is required to create refresh session")

    raw_token = generate_raw_token()
    token_hash = hash_token(raw_token)
    expires_at = datetime.now(timezone.utc) + REFRESH_TTL

    session = RefreshToken.objects.create(
        user_id=int(user_id),
        token_hash=token_hash,
        expires_at=expires_at,
        user_agent=str(user_agent)[:500] if user_agent else None,
        ip_address=str(ip)[:45] if ip else None
    )

    return {"raw_token": raw_token, "expires_at": expires_at.isoformat()}

def rotate_refresh_token(raw_token: str, ip: str = None, user_agent: str = None):
    if not raw_token:
        return {"success": False, "reason": "TOKEN_MISSING", "message": "Refresh token cookie missing"}

    token_hash = hash_token(raw_token)
    now = datetime.now(timezone.utc)

    session = RefreshToken.objects.filter(token_hash=token_hash).first()
    if not session:
        return {"success": False, "reason": "INVALID_TOKEN", "message": "Refresh token not found"}

    user = Profile.objects.filter(id=session.user_id, status="active").first()
    if not user:
        return {"success": False, "reason": "USER_INACTIVE", "message": "User account inactive"}

    # Handle revoked session (grace window check vs replay attack)
    if session.revoked_at is not None:
        revoked_diff = (now - session.revoked_at).total_seconds()
        if revoked_diff <= CONCURRENCY_GRACE_SECONDS:
            # Valid concurrent request within 15-second grace window
            return {
                "success": True,
                "user": user,
                "new_token": raw_token,
                "grace_window": True,
                "expires_at": session.expires_at.isoformat(),
            }
        else:
            # Replay attack outside grace window! Revoke all sessions for this user
            print(f"🚨 [Security] Replay attack detected on refresh token for user {user.id}! Revoking all sessions.")
            revoke_all_user_sessions(user.id)
            return {
                "success": False,
                "reason": "REPLAY_ATTACK_DETECTED",
                "message": "Security compromise detected. All active sessions have been terminated."
            }

    # Check expiration
    if session.expires_at < now:
        return {"success": False, "reason": "EXPIRED", "message": "Refresh token has expired"}

    # Issue new token
    new_raw_token = generate_raw_token()
    new_token_hash = hash_token(new_raw_token)
    new_expires_at = now + REFRESH_TTL

    # Atomic conditional update
    rows_updated = RefreshToken.objects.filter(
        id=session.id,
        revoked_at__isnull=True
    ).update(
        revoked_at=now,
        replaced_by_hash=new_token_hash
    )

    if rows_updated == 0:
        # Sibling concurrent request just rotated it
        refreshed = RefreshToken.objects.filter(id=session.id).first()
        return {
            "success": True,
            "user": user,
            "new_token": raw_token,
            "grace_window": True,
            "expires_at": session.expires_at.isoformat()
        }

    # Create new active refresh token row
    RefreshToken.objects.create(
        user_id=user.id,
        token_hash=new_token_hash,
        expires_at=new_expires_at,
        user_agent=str(user_agent)[:500] if user_agent else None,
        ip_address=str(ip)[:45] if ip else None
    )

    return {
        "success": True,
        "user": user,
        "new_token": new_raw_token,
        "grace_window": False,
        "expires_at": new_expires_at.isoformat(),
    }

def revoke_all_user_sessions(user_id: int):
    now = datetime.now(timezone.utc)
    return RefreshToken.objects.filter(
        user_id=int(user_id),
        revoked_at__isnull=True
    ).update(revoked_at=now)

def revoke_session_by_token(raw_token: str):
    if not raw_token:
        return 0
    token_hash = hash_token(raw_token)
    now = datetime.now(timezone.utc)
    return RefreshToken.objects.filter(
        token_hash=token_hash,
        revoked_at__isnull=True
    ).update(revoked_at=now)
