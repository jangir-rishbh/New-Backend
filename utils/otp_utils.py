import random
import time
from config.redis_client import redis_client, redis_hset
from config.email_service import send_email, send_email_async

OTP_EXPIRY_SECONDS = 300  # 5 minutes
RESEND_COOLDOWN_SECONDS = 30  # 30 seconds
MAX_ATTEMPTS = 5

def get_otp_expiry_ttl() -> int:
    try:
        from config.product_cache import get_cache_settings
        return int(get_cache_settings().get("otpExpiry", OTP_EXPIRY_SECONDS))
    except Exception:
        return OTP_EXPIRY_SECONDS

def get_otp_cooldown_ttl() -> int:
    try:
        from config.product_cache import get_cache_settings
        return int(get_cache_settings().get("otpCooldown", RESEND_COOLDOWN_SECONDS))
    except Exception:
        return RESEND_COOLDOWN_SECONDS

in_memory_otp_store = {}
in_memory_cooldown_store = {}

def mask_email(email: str) -> str:
    if not email or "@" not in email:
        return "***"
    local, domain = email.strip().lower().split("@", 1)
    if len(local) <= 2:
        masked_local = f"{local[0] if local else ''}***"
    else:
        masked_local = f"{local[:2]}****{local[-1]}"
    return f"{masked_local}@{domain}"

def generate_otp() -> str:
    return str(random.randint(100000, 999999))

def store_otp(email: str, purpose: str = "generic"):
    norm_email = email.strip().lower()
    cooldown_key = f"cooldown:{norm_email}"
    otp_key = f"otp:{norm_email}"

    # Check cooldown in Redis
    if not getattr(redis_client, "is_noop", False):
        try:
            ttl = redis_client.ttl(cooldown_key)
            if ttl and ttl > 0:
                return {
                    "success": False,
                    "cooldown": True,
                    "ttl": ttl,
                    "message": f"Please wait {ttl} seconds before requesting a new OTP."
                }
        except Exception as err:
            print(f"[OTP Cooldown Check Warning]: {err}")
    else:
        now = time.time()
        expiry = in_memory_cooldown_store.get(norm_email, 0)
        if expiry > now:
            remaining = int(expiry - now)
            return {
                "success": False,
                "cooldown": True,
                "ttl": remaining,
                "message": f"Please wait {remaining} seconds before requesting a new OTP."
            }

    otp = generate_otp()

    # Store in Redis
    stored_in_redis = False
    if not getattr(redis_client, "is_noop", False):
        try:
            expiry_ttl = get_otp_expiry_ttl()
            cooldown_ttl = get_otp_cooldown_ttl()
            redis_hset(redis_client, otp_key, {"otp": str(otp), "attempts": 0, "purpose": purpose})
            redis_client.expire(otp_key, expiry_ttl)
            redis_client.set(cooldown_key, "1", ex=cooldown_ttl)
            stored_in_redis = True
        except Exception as err:
            print(f"[OTP Store Error in Redis]: {err}")

    if not stored_in_redis:
        expiry_ttl = get_otp_expiry_ttl()
        cooldown_ttl = get_otp_cooldown_ttl()
        in_memory_otp_store[norm_email] = {"otp": str(otp), "attempts": 0, "expires": time.time() + expiry_ttl}
        in_memory_cooldown_store[norm_email] = time.time() + cooldown_ttl

    return {"success": True, "otp": otp, "cooldown": False}

def verify_otp(email: str, input_otp: str, purpose: str = "generic"):
    norm_email = email.strip().lower()
    otp_key = f"otp:{norm_email}"

    if not getattr(redis_client, "is_noop", False):
        try:
            raw = redis_client.hgetall(otp_key)
            if raw and "otp" in raw:
                stored_otp = raw.get("otp")
                attempts = int(raw.get("attempts") or 0)

                if attempts >= MAX_ATTEMPTS:
                    redis_client.delete(otp_key)
                    return {"valid": False, "reason": "LOCKED_OUT", "message": "Maximum OTP verification attempts exceeded. Please request a new OTP."}

                if str(stored_otp).strip() == str(input_otp).strip():
                    redis_client.delete(otp_key)
                    return {"valid": True, "message": "OTP verified successfully."}
                else:
                    new_attempts = redis_client.hincrby(otp_key, "attempts", 1)
                    remaining = MAX_ATTEMPTS - new_attempts
                    if remaining <= 0:
                        redis_client.delete(otp_key)
                        return {"valid": False, "reason": "LOCKED_OUT", "message": "Maximum OTP verification attempts exceeded. Please request a new OTP."}
                    return {"valid": False, "reason": "INVALID", "remainingAttempts": remaining, "message": f"Invalid OTP. {remaining} attempts remaining."}
        except Exception as err:
            print(f"[OTP Verify Error in Redis]: {err}")

    # In-memory check
    record = in_memory_otp_store.get(norm_email)
    if not record or record["expires"] < time.time():
        in_memory_otp_store.pop(norm_email, None)
        return {"valid": False, "reason": "NOT_FOUND", "message": "OTP has expired or was not requested."}

    if record["attempts"] >= MAX_ATTEMPTS:
        in_memory_otp_store.pop(norm_email, None)
        return {"valid": False, "reason": "LOCKED_OUT", "message": "Maximum OTP verification attempts exceeded. Please request a new OTP."}

    if str(record["otp"]).strip() == str(input_otp).strip():
        in_memory_otp_store.pop(norm_email, None)
        return {"valid": True, "message": "OTP verified successfully."}
    else:
        record["attempts"] += 1
        remaining = MAX_ATTEMPTS - record["attempts"]
        if remaining <= 0:
            in_memory_otp_store.pop(norm_email, None)
            return {"valid": False, "reason": "LOCKED_OUT", "message": "Maximum OTP verification attempts exceeded. Please request a new OTP."}
        return {"valid": False, "reason": "INVALID", "remainingAttempts": remaining, "message": f"Invalid OTP. {remaining} attempts remaining."}

def send_otp_email(to_email: str, otp: str, purpose_label: str = "verification", background: bool = False):
    subject = f"Your Ma Baba Cloth Store {purpose_label.title()} OTP: {otp}"
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 500px; margin: 0 auto; padding: 20px; border: 1px solid #e0e0e0; border-radius: 8px;">
        <h2 style="color: #4f46e5; margin-bottom: 8px;">Ma Baba Cloth Store</h2>
        <p style="font-size: 15px; color: #374151;">Use the One-Time Password (OTP) below to complete your {purpose_label}:</p>
        <div style="background-color: #f3f4f6; padding: 14px; text-align: center; border-radius: 6px; margin: 20px 0;">
            <span style="font-size: 28px; font-weight: bold; letter-spacing: 5px; color: #111827;">{otp}</span>
        </div>
        <p style="font-size: 13px; color: #6b7280;">This OTP is valid for 5 minutes. For security reasons, do not share this OTP with anyone.</p>
    </div>
    """
    if background:
        return send_email_async(to_email, subject, html, text_body=f"Your OTP is: {otp}")
    return send_email(to_email, subject, html, text_body=f"Your OTP is: {otp}")

