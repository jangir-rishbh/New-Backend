# Ma Baba Cloth Store — Authentication & Security Migration Plan

---

## 1. Authentication Architecture Overview

The existing Express backend uses a dual-token, cookie-rotated authentication architecture:
1. **Short-lived JWT Access Token**:
   - Alg: `HS256` (HMAC with SHA-256)
   - Expiration: `15m` (configurable via `JWT_EXPIRES_IN`)
   - Secret: `JWT_SECRET` (strictly validated >= 32 characters in production)
   - Payload claims:
     ```json
     {
       "userId": 14,
       "sub": "14",
       "email": "customer@mababa.store",
       "role": "customer",
       "isAdmin": false,
       "iat": 1730000000,
       "exp": 1730000900
     }
     ```
   - Delivery: Sent in response body as `token` or `accessToken`. Attached by frontend/admin in request headers as `Authorization: Bearer <token>`.

2. **Long-lived Refresh Token (HttpOnly Cookie)**:
   - Secret: 384-bit cryptographically secure random base64url string.
   - Storage: SHA-256 hashed in `public.refresh_tokens` table.
   - Cookie name: `mb_refresh_token`
   - Cookie flags: `HttpOnly=true`, `SameSite=none` (in prod) / `lax` (in dev), `Secure=true` (in prod), `Path=/`.
   - Rotation Engine: Atomic conditional update (`WHERE id = session.id AND revoked_at IS NULL`).
   - Grace Window: 15 seconds to support concurrent parallel requests without logging out the user.
   - Replay Protection: If an old revoked token is reused outside the 15-second grace window, an attack is detected and ALL sessions for that user are immediately revoked.

3. **Password Hashing**:
   - Algorithm: `bcrypt` (10 salt rounds).
   - Validation: `bcrypt.compare()` / `bcrypt.hash()`. Compatible with Python's `bcrypt` library.

4. **Single-Use Password Reset Token (P0 Security Remediation)**:
   - Alg: `HS256`
   - Expiration: `10m`
   - Claims: `{ userId, email, purpose: "password_reset", jti: "<unique-uuid>" }`
   - Distributed Single-Use: Consumed JTI is recorded in Redis with 10-minute TTL to prevent token replay attacks.

5. **OTP Verification & Rate Limiting (P1 Security Remediation)**:
   - Redis Hash key: `otp:{email}` -> `{ otp: "123456", attempts: 0 }` (5 minutes TTL).
   - Cooldown key: `cooldown:{email}` -> 30 seconds TTL.
   - Atomic Lua script checks cooldown BEFORE dispatching email/SMS. If active, returns HTTP 429 Too Many Requests without sending email.
   - Maximum 5 attempts before lockout.

---

## 2. DRF Implementation Strategy

### A. Custom Authentication Class (`common/authentication.py` / `middlewares/authenticate.py`)
```python
import jwt
from rest_framework import authentication, exceptions
from django.conf import settings
from db.models import Profile

class CustomJWTAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.headers.get('Authorization') or request.headers.get('authorization')
        if not auth_header:
            return None  # Let permission classes decide if auth is mandatory
        
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            return None

        token = parts[1]
        try:
            payload = jwt.decode(token, settings.JWT_SECRET, algorithms=['HS256'])
            user_id = payload.get('userId') or payload.get('sub')
            user = Profile.objects.filter(id=user_id, status='active').first()
            if not user:
                raise exceptions.AuthenticationFailed({'code': 'USER_NOT_FOUND', 'message': 'User account inactive or not found.'})
            
            # Attach custom properties
            user.is_admin_flag = bool(payload.get('isAdmin') or payload.get('role') in ['admin', 'super_admin'])
            user.jwt_payload = payload
            return (user, token)
        except jwt.ExpiredSignatureError:
            raise exceptions.AuthenticationFailed({'code': 'TOKEN_EXPIRED', 'message': 'Access token has expired. Please refresh your session.'})
        except jwt.InvalidTokenError:
            raise exceptions.AuthenticationFailed({'code': 'TOKEN_INVALID', 'message': 'Invalid access token.'})
```

### B. Admin Permission Enforcement (`common/permissions.py`)
Matches `middlewares/requireAdmin.js`:
1. Check `user.is_admin_flag`.
2. Real-time DB lookup in `admin_users` table:
   ```python
   admin_entry = AdminUser.objects.filter(user_id=request.user.id).first()
   if not admin_entry:
       raise PermissionDenied({'success': False, 'message': 'Forbidden: Account is not registered in the administrators registry.'})
   request.admin = admin_entry
   ```

### C. Password Hashing Compatibility
Python's `bcrypt` package matches Node.js `bcrypt` output bit-for-bit:
```python
import bcrypt

def check_password_hash(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def generate_password_hash(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(plain_password.encode('utf-8'), salt).decode('utf-8')
```
Existing passwords in `profiles.password_hash` will authenticate transparently with zero migration needed!

