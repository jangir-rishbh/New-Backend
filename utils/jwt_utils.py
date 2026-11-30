import os
import time
import uuid
import jwt
from django.conf import settings
from config.redis_client import redis_client

DEFAULT_DEV_SECRET = "mababa_dev_jwt_secret_do_not_use_in_production_99a8b7c6d5e4f3a2b1"
JWT_SECRET = getattr(settings, "JWT_SECRET", None) or os.getenv("JWT_SECRET") or DEFAULT_DEV_SECRET
JWT_EXPIRES_IN_SECONDS = 15 * 60  # 15 minutes
RESET_TOKEN_EXPIRES_IN_SECONDS = 10 * 60  # 10 minutes

in_memory_consumed_reset_tokens = set()

def extract_bearer_token(auth_header: str):
    if not auth_header or not isinstance(auth_header, str):
        return None
    parts = auth_header.strip().split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    return None

def sign_access_token(user):
    if not user or not user.id:
        raise ValueError("Cannot sign JWT without valid user object and ID")

    now = int(time.time())
    is_admin = bool(
        getattr(user, "is_admin_flag", False) or
        getattr(user, "is_admin", False) or
        getattr(user, "role", "") in ("admin", "super_admin")
    )
    payload = {
        "userId": int(user.id),
        "sub": str(user.id),
        "email": user.email,
        "role": getattr(user, "role", "customer"),
        "isAdmin": is_admin,
        "iat": now,
        "exp": now + JWT_EXPIRES_IN_SECONDS,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def verify_access_token(token: str):
    if not token or not isinstance(token, str):
        return {"valid": False, "expired": False, "payload": None, "error": "Token is required"}

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return {"valid": True, "expired": False, "payload": payload, "error": None}
    except jwt.ExpiredSignatureError:
        return {"valid": False, "expired": True, "payload": None, "error": "Token has expired"}
    except jwt.InvalidTokenError as err:
        return {"valid": False, "expired": False, "payload": None, "error": str(err)}

def sign_password_reset_token(user):
    if not user or not user.id or not user.email:
        raise ValueError("Cannot issue password reset token without valid user ID and email")

    jti = str(uuid.uuid4())
    now = int(time.time())
    payload = {
        "userId": int(user.id),
        "sub": str(user.id),
        "email": user.email.lower().strip(),
        "purpose": "password_reset",
        "jti": jti,
        "iat": now,
        "exp": now + RESET_TOKEN_EXPIRES_IN_SECONDS,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def verify_password_reset_token(token: str):
    if not token or not isinstance(token, str):
        return {"valid": False, "reason": "TOKEN_MISSING", "error": "Password reset token is required"}

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        return {"valid": False, "reason": "TOKEN_EXPIRED", "error": "Password reset token has expired"}
    except jwt.InvalidTokenError as err:
        return {"valid": False, "reason": "TOKEN_INVALID", "error": str(err)}

    if payload.get("purpose") != "password_reset":
        return {"valid": False, "reason": "PURPOSE_MISMATCH", "error": "Token purpose is not password_reset"}

    jti = payload.get("jti")
    if not jti:
        return {"valid": False, "reason": "TOKEN_INVALID", "error": "Missing token identifier"}

    # Check replay in Redis
    try:
        if redis_client and not getattr(redis_client, "is_noop", False):
            consumed = redis_client.get(f"revoked_jti:{jti}")
            if consumed:
                return {"valid": False, "reason": "TOKEN_REUSED", "error": "Password reset token has already been used"}
        else:
            if jti in in_memory_consumed_reset_tokens:
                return {"valid": False, "reason": "TOKEN_REUSED", "error": "Password reset token has already been used"}
    except Exception as err:
        print(f"[Reset Token Verify Error]: {err}")

    return {
        "valid": True,
        "payload": {
            "userId": int(payload["userId"]),
            "email": payload["email"],
            "jti": jti,
        },
        "error": None
    }

def get_token_revocation_ttl() -> int:
    try:
        from config.product_cache import get_cache_settings
        return int(get_cache_settings().get("tokenRevocation", RESET_TOKEN_EXPIRES_IN_SECONDS))
    except Exception:
        return RESET_TOKEN_EXPIRES_IN_SECONDS

def consume_password_reset_token(token: str):
    res = verify_password_reset_token(token)
    if not res["valid"]:
        return False

    jti = res["payload"]["jti"]
    try:
        if redis_client and not getattr(redis_client, "is_noop", False):
            redis_client.set(f"revoked_jti:{jti}", "1", ex=get_token_revocation_ttl())
        else:
            in_memory_consumed_reset_tokens.add(jti)
        return True
    except Exception as err:
        print(f"[Reset Token Consume Warning]: {err}")
        in_memory_consumed_reset_tokens.add(jti)
        return True

