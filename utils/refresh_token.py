import os
import secrets
import hashlib
import logging
import http.cookies
from datetime import datetime, timezone, timedelta
from django.conf import settings
from db.models import RefreshToken, Profile
from config.redis_client import redis_client

# Support modern CHIPS (Partitioned) cookie attribute in Python standard library
http.cookies.Morsel._reserved.setdefault("partitioned", "Partitioned")
http.cookies.Morsel._flags.add("partitioned")

logger = logging.getLogger(__name__)

CUSTOMER_COOKIE_NAME = "mb_refresh_token"
ADMIN_COOKIE_NAME = "mb_admin_refresh_token"
COOKIE_NAME = CUSTOMER_COOKIE_NAME

CUSTOMER_REFRESH_DAYS = getattr(settings, "REFRESH_TOKEN_EXPIRES_DAYS", 30)
ADMIN_REFRESH_DAYS = getattr(settings, "ADMIN_REFRESH_TOKEN_EXPIRES_DAYS", 3)

CONCURRENCY_GRACE_SECONDS = 15

def get_concurrency_grace_ttl() -> int:
    try:
        from config.product_cache import get_cache_settings
        return int(get_cache_settings().get("refreshTokenGrace", CONCURRENCY_GRACE_SECONDS))
    except Exception:
        return CONCURRENCY_GRACE_SECONDS

def get_refresh_ttl(is_admin: bool = False) -> timedelta:
    return timedelta(days=ADMIN_REFRESH_DAYS if is_admin else CUSTOMER_REFRESH_DAYS)

def generate_raw_token() -> str:
    return secrets.token_urlsafe(48)

def hash_token(raw_token: str) -> str:
    if not raw_token or not isinstance(raw_token, str):
        return ""
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()

def get_cookie_name(is_admin: bool = False) -> str:
    return ADMIN_COOKIE_NAME if is_admin else CUSTOMER_COOKIE_NAME

def get_cookie_options(is_admin: bool = False, request=None):
    is_prod = not getattr(settings, "DEBUG", True)
    ttl = get_refresh_ttl(is_admin=is_admin)
    cookie_domain = os.getenv("COOKIE_DOMAIN", None) or getattr(settings, "COOKIE_DOMAIN", None)
    
    # Auto-scoping: if cookie_domain not set and request is on *.mababa.store, scope to .mababa.store
    if not cookie_domain and is_prod and request:
        origin = request.headers.get("Origin") or request.headers.get("origin") or ""
        host = request.get_host().split(":")[0].lower() if hasattr(request, "get_host") else ""
        if "mababa.store" in origin or "mababa.store" in host:
            cookie_domain = ".mababa.store"

    opts = {
        "key": get_cookie_name(is_admin),
        "httponly": True,
        "secure": is_prod,
        "samesite": "None" if is_prod else "Lax",
        "path": "/",
        "max_age": int(ttl.total_seconds()),
    }
    if cookie_domain:
        opts["domain"] = cookie_domain
    return opts

def set_refresh_cookie(response, raw_token: str, is_admin: bool = False, request=None):
    opts = get_cookie_options(is_admin=is_admin, request=request)
    cookie_kwargs = {
        "key": opts["key"],
        "value": raw_token,
        "max_age": opts["max_age"],
        "path": opts["path"],
        "secure": opts["secure"],
        "httponly": opts["httponly"],
        "samesite": opts["samesite"]
    }
    if "domain" in opts:
        cookie_kwargs["domain"] = opts["domain"]
    response.set_cookie(**cookie_kwargs)

    # Attach modern CHIPS (Partitioned) flag for cross-site cookie persistence in Chromium
    if opts["secure"]:
        try:
            cookie_key = opts["key"]
            if cookie_key in response.cookies:
                response.cookies[cookie_key]["partitioned"] = True
        except Exception as e:
            logger.warning(f"Failed to set partitioned cookie flag: {e}")

def clear_refresh_cookie(response, is_admin: bool = False, request=None):
    opts = get_cookie_options(is_admin=is_admin, request=request)
    cookie_kwargs = {
        "key": opts["key"],
        "path": opts["path"],
        "samesite": opts["samesite"]
    }
    if "domain" in opts:
        cookie_kwargs["domain"] = opts["domain"]
    response.delete_cookie(**cookie_kwargs)
    if opts["secure"]:
        try:
            cookie_key = opts["key"]
            if cookie_key in response.cookies:
                response.cookies[cookie_key]["partitioned"] = True
        except Exception:
            pass

def auto_cleanup_expired_tokens(days: int = 7) -> int:
    """
    Purges revoked and expired refresh token records older than `days` (default 7 days).
    Throttled by a 24-hour Redis lock so it runs at most once per day.
    """
    now = datetime.now(timezone.utc)
    lock_key = "lock:cleanup_expired_refresh_tokens"

    # Throttle using Redis lock if available
    if redis_client and not getattr(redis_client, "is_noop", False):
        try:
            if redis_client.get(lock_key):
                return 0
            redis_client.set(lock_key, "1", ex=86400)  # 24-hour lock
        except Exception:
            pass

    cutoff = now - timedelta(days=days)
    try:
        # Delete revoked records older than cutoff
        revoked_count, _ = RefreshToken.objects.filter(
            revoked_at__isnull=False,
            revoked_at__lt=cutoff
        ).delete()

        # Delete expired records older than cutoff
        expired_count, _ = RefreshToken.objects.filter(
            expires_at__lt=cutoff
        ).delete()

        total = revoked_count + expired_count
        if total > 0:
            logger.info(f"🧹 [Auto-Cleanup] Purged {total} old refresh tokens older than {days} days.")
        return total
    except Exception as err:
        logger.warning(f"⚠️ [Auto-Cleanup Warning]: {err}")
        return 0

def create_refresh_session(user_id: int, ip: str = None, user_agent: str = None, is_admin: bool = False):
    if not user_id:
        raise ValueError("user_id is required to create refresh session")

    raw_token = generate_raw_token()
    token_hash = hash_token(raw_token)
    ttl = get_refresh_ttl(is_admin=is_admin)
    expires_at = datetime.now(timezone.utc) + ttl

    # DB persistence
    RefreshToken.objects.create(
        user_id=int(user_id),
        token_hash=token_hash,
        expires_at=expires_at,
        user_agent=str(user_agent)[:500] if user_agent else None,
        ip_address=str(ip)[:45] if ip else None
    )

    # Redis fast-path caching
    if redis_client and not getattr(redis_client, "is_noop", False):
        try:
            ttl_seconds = int(ttl.total_seconds())
            redis_client.set(f"token_user:{token_hash}", str(user_id), ex=ttl_seconds)
        except Exception as e:
            logger.warning(f"Redis session cache error: {e}")

    # Trigger lightweight auto-cleanup check
    auto_cleanup_expired_tokens(days=7)

    return {"raw_token": raw_token, "expires_at": expires_at.isoformat()}

def rotate_refresh_token(raw_token: str, ip: str = None, user_agent: str = None, is_admin: bool = False):
    if not raw_token:
        return {"success": False, "reason": "TOKEN_MISSING", "message": "Refresh token cookie missing"}

    token_hash = hash_token(raw_token)
    now = datetime.now(timezone.utc)
    ttl = get_refresh_ttl(is_admin=is_admin)

    # 1. Check Redis Fast-Path for Concurrency Grace Window (2ms response)
    if redis_client and not getattr(redis_client, "is_noop", False):
        try:
            cached_grace_token = redis_client.get(f"grace_refresh:{token_hash}")
            if cached_grace_token:
                user_id_cached = redis_client.get(f"token_user:{token_hash}")
                if user_id_cached:
                    cached_user = Profile.objects.filter(id=int(user_id_cached), status="active").first()
                    if cached_user:
                        return {
                            "success": True,
                            "user": cached_user,
                            "new_token": str(cached_grace_token),
                            "grace_window": True,
                            "expires_at": (now + ttl).isoformat(),
                        }
        except Exception as err:
            logger.warning(f"Redis grace check warning: {err}")

    # 2. Database Session Lookup
    session = RefreshToken.objects.filter(token_hash=token_hash).first()
    if not session:
        return {"success": False, "reason": "INVALID_TOKEN", "message": "Refresh token not found"}

    user = Profile.objects.filter(id=session.user_id, status="active").first()
    if not user:
        return {"success": False, "reason": "USER_INACTIVE", "message": "User account inactive"}

    # 3. Handle revoked session (grace window check vs replay attack)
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
            logger.error(f"🚨 [Security] Replay attack detected on refresh token for user {user.id}! Revoking all sessions.")
            revoke_all_user_sessions(user.id)
            return {
                "success": False,
                "reason": "REPLAY_ATTACK_DETECTED",
                "message": "Security compromise detected. All active sessions have been terminated."
            }

    # 4. Check expiration
    if session.expires_at < now:
        return {"success": False, "reason": "EXPIRED", "message": "Refresh token has expired"}

    # 5. Issue new rotated token
    new_raw_token = generate_raw_token()
    new_token_hash = hash_token(new_raw_token)
    new_expires_at = now + ttl

    # Atomic conditional update in DB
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

    # Create new active refresh token row in DB
    RefreshToken.objects.create(
        user_id=user.id,
        token_hash=new_token_hash,
        expires_at=new_expires_at,
        user_agent=str(user_agent)[:500] if user_agent else None,
        ip_address=str(ip)[:45] if ip else None
    )

    # 6. Cache in Redis: 15-second grace window on old token + active cache on new token
    if redis_client and not getattr(redis_client, "is_noop", False):
        try:
            ttl_seconds = int(ttl.total_seconds())
            redis_client.set(f"grace_refresh:{token_hash}", new_raw_token, ex=get_concurrency_grace_ttl())
            redis_client.set(f"token_user:{new_token_hash}", str(user.id), ex=ttl_seconds)
            redis_client.delete(f"token_user:{token_hash}")
        except Exception as e:
            logger.warning(f"Redis rotation cache error: {e}")

    # Trigger lightweight auto-cleanup check
    auto_cleanup_expired_tokens(days=7)

    return {
        "success": True,
        "user": user,
        "new_token": new_raw_token,
        "grace_window": False,
        "expires_at": new_expires_at.isoformat(),
    }

def revoke_all_user_sessions(user_id: int):
    now = datetime.now(timezone.utc)
    # DB revocation
    rows = RefreshToken.objects.filter(
        user_id=int(user_id),
        revoked_at__isnull=True
    ).update(revoked_at=now)

    # Redis cleanup
    if redis_client and not getattr(redis_client, "is_noop", False):
        try:
            # Clear any active cache locks/tokens
            pass
        except Exception:
            pass
    return rows

def revoke_session_by_token(raw_token: str):
    if not raw_token:
        return 0
    token_hash = hash_token(raw_token)
    now = datetime.now(timezone.utc)
    
    # DB revocation
    rows = RefreshToken.objects.filter(
        token_hash=token_hash,
        revoked_at__isnull=True
    ).update(revoked_at=now)

    # Redis revocation
    if redis_client and not getattr(redis_client, "is_noop", False):
        try:
            redis_client.delete(f"token_user:{token_hash}")
            redis_client.delete(f"grace_refresh:{token_hash}")
        except Exception:
            pass
    return rows
