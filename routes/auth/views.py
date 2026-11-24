import os
import requests
import bcrypt
from datetime import datetime, timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit

from db.models import Profile, AdminUser, UserDetail, Address
from utils.jwt_utils import (
    sign_access_token,
    sign_password_reset_token,
    verify_password_reset_token,
    consume_password_reset_token,
)
from utils.refresh_token import (
    COOKIE_NAME,
    CUSTOMER_COOKIE_NAME,
    ADMIN_COOKIE_NAME,
    get_cookie_name,
    create_refresh_session,
    set_refresh_cookie,
    clear_refresh_cookie,
    rotate_refresh_token,
    revoke_session_by_token,
    revoke_all_user_sessions,
)

def is_admin_request(request) -> bool:
    client_hdr = request.headers.get("x-app-client", "").strip().lower()
    if not client_hdr:
        client_hdr = request.META.get("HTTP_X_APP_CLIENT", "").strip().lower()
    if client_hdr == "admin":
        return True
    data = getattr(request, "data", {})
    if isinstance(data, dict) and str(data.get("appClient", "")).strip().lower() == "admin":
        return True
    if str(request.query_params.get("client", "")).strip().lower() == "admin":
        return True
    return False
from utils.otp_utils import (
    store_otp,
    verify_otp,
    send_otp_email,
    mask_email,
)

def hash_pw(plain: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(plain.encode("utf-8"), salt).decode("utf-8")

def check_pw(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False

def get_client_ip(request):
    x_forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded:
        return x_forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")

class SignupView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data or {}
        full_name = data.get("fullName", "").strip()
        email = data.get("email", "").strip().lower()
        password = data.get("password", "")
        phone = data.get("phone", "").strip()
        gender = data.get("gender")
        dob = data.get("dob")
        address = data.get("address", "").strip()
        city = data.get("city", "").strip()
        state = data.get("state", "").strip()
        pincode = data.get("pincode", "").strip()
        country = data.get("country", "India")
        profile_image = data.get("profileImage")
        email_verified = bool(data.get("emailVerified", False))

        if not full_name or not email or not password or not phone:
            return Response({
                "success": False,
                "message": "fullName, email, password, and phone are required."
            }, status=status.HTTP_400_BAD_REQUEST)

        if len(password) < 6:
            return Response({
                "success": False,
                "message": "Password must be at least 6 characters."
            }, status=status.HTTP_400_BAD_REQUEST)

        if Profile.objects.filter(email=email).exists():
            return Response({
                "success": False,
                "message": "User with this email already exists."
            }, status=status.HTTP_400_BAD_REQUEST)

        hashed_password = hash_pw(password)
        profile = Profile.objects.create(
            full_name=full_name,
            email=email,
            password_hash=hashed_password,
            phone=phone,
            email_verified=email_verified,
            status="active",
            role="customer"
        )

        if gender or dob or profile_image:
            UserDetail.objects.create(
                user=profile,
                gender=gender or None,
                dob=dob or None,
                profile_image_url=profile_image or None
            )

        if address or city or pincode:
            Address.objects.create(
                user=profile,
                address_line1=address or "",
                city=city or "",
                state=state or "",
                pincode=pincode or "",
                country=country or "India"
            )

        return Response({
            "success": True,
            "message": "Profile created successfully.",
            "data": {
                "id": profile.id,
                "full_name": profile.full_name,
                "email": profile.email,
                "phone": profile.phone,
                "email_verified": profile.email_verified,
                "status": profile.status,
                "role": profile.role,
                "created_at": profile.created_at.isoformat(),
            }
        }, status=status.HTTP_201_CREATED)

@method_decorator(ratelimit(key='ip', rate='5/m', method='POST', block=True), name='post')
class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data or {}
        email = data.get("email", "").strip().lower()
        password = data.get("password", "")

        if not email or not password:
            return Response({
                "success": False,
                "message": "Email and password are required."
            }, status=status.HTTP_400_BAD_REQUEST)

        user = Profile.objects.filter(email=email).first()
        if not user or not check_pw(password, user.password_hash):
            return Response({
                "success": False,
                "message": "Invalid email or password."
            }, status=status.HTTP_401_UNAUTHORIZED)

        if user.status == "suspended":
            return Response({
                "success": False,
                "message": "Your account has been suspended. Please contact customer support."
            }, status=status.HTTP_403_FORBIDDEN)

        user.last_login_at = datetime.now(timezone.utc)
        user.save(update_fields=["last_login_at"])

        admin_user = AdminUser.objects.filter(user_id=user.id).first()
        is_admin = bool(admin_user)

        if not user.email_verified:
            return Response({
                "success": True,
                "message": "Email not verified. Please verify your email to continue.",
                "data": {
                    "emailNotVerified": True,
                    "email": email,
                    "isAdmin": is_admin,
                }
            }, status=status.HTTP_200_OK)

        return Response({
            "success": True,
            "message": "Credentials valid. Choose OTP method to login.",
            "data": {
                "otpMethodRequired": True,
                "email": email,
                "isAdmin": is_admin,
            }
        }, status=status.HTTP_200_OK)

@method_decorator(ratelimit(key='ip', rate='5/m', method='POST', block=True), name='post')
class LoginVerifyOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data or {}
        email = data.get("email", "").strip().lower()
        otp = data.get("otp", "").strip()

        if not email or not otp:
            return Response({
                "success": False,
                "message": "Email and OTP are required."
            }, status=status.HTTP_400_BAD_REQUEST)

        result = verify_otp(email, otp, purpose="login")
        if not result["valid"]:
            status_code = status.HTTP_429_TOO_MANY_REQUESTS if result.get("reason") == "LOCKED_OUT" else status.HTTP_400_BAD_REQUEST
            return Response({
                "success": False,
                "message": result["message"],
                "data": {
                    "remainingAttempts": result.get("remainingAttempts", 0)
                }
            }, status=status_code)

        user = Profile.objects.filter(email=email).first()
        if not user:
            return Response({
                "success": False,
                "message": "User not found."
            }, status=status.HTTP_401_UNAUTHORIZED)

        admin_user = AdminUser.objects.filter(user_id=user.id).first()
        is_admin = bool(admin_user)
        is_super = bool((admin_user and admin_user.is_super_admin) or user.role == "super_admin")
        resolved_role = "super_admin" if is_super else ("admin" if is_admin else (user.role or "customer"))

        user.is_admin_flag = is_admin
        user.role = resolved_role

        user_details = UserDetail.objects.filter(user_id=user.id).first()

        ip = get_client_ip(request)
        ua = request.META.get("HTTP_USER_AGENT")

        session_info = create_refresh_session(user.id, ip=ip, user_agent=ua, is_admin=is_admin_request(request))
        access_token = sign_access_token(user)

        user_dict = {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "email_verified": user.email_verified,
            "status": user.status,
            "role": resolved_role,
            "gender": user_details.gender if user_details else None,
            "dob": user_details.dob.isoformat() if (user_details and user_details.dob) else None,
            "profile_image_url": user_details.profile_image_url if user_details else None,
        }

        res = Response({
            "success": True,
            "message": "Login successful.",
            "data": {
                "user": user_dict,
                "accessToken": access_token,
                "expiresIn": 900,
                "session": {
                    "access_token": access_token,
                    "refresh_token": "",
                },
                "isAdmin": is_admin,
            }
        }, status=status.HTTP_200_OK)

        set_refresh_cookie(res, session_info["raw_token"], is_admin=is_admin_request(request), request=request)
        return res

@method_decorator(ratelimit(key='ip', rate='5/m', method='POST', block=True), name='post')
class LoginSendVerifyOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data or {}).get("email", "").strip().lower()
        if not email:
            return Response({"success": False, "message": "Email is required."}, status=status.HTTP_400_BAD_REQUEST)

        store_res = store_otp(email, purpose="login_verification")
        if not store_res["success"] or store_res.get("cooldown"):
            ttl = store_res.get("ttl", 30)
            return Response({
                "success": False,
                "message": f"Please wait {ttl} seconds before requesting another OTP.",
                "data": {"remainingCooldown": ttl}
            }, status=status.HTTP_429_TOO_MANY_REQUESTS)

        sent = send_otp_email(email, store_res["otp"], purpose_label="login email verification", background=False)
        if not sent:
            return Response({"success": False, "message": "Failed to dispatch verification email. Please try again."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response({"success": True, "message": "Verification OTP sent to your email."}, status=status.HTTP_200_OK)

@method_decorator(ratelimit(key='ip', rate='5/m', method='POST', block=True), name='post')
class LoginVerifyEmailView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data or {}
        email = data.get("email", "").strip().lower()
        otp = data.get("otp", "").strip()

        if not email or not otp:
            return Response({"success": False, "message": "Email and OTP are required."}, status=status.HTTP_400_BAD_REQUEST)

        v_res = verify_otp(email, otp, purpose="email_verification")
        if not v_res["valid"]:
            status_code = status.HTTP_429_TOO_MANY_REQUESTS if v_res.get("reason") == "LOCKED_OUT" else status.HTTP_400_BAD_REQUEST
            return Response({
                "success": False,
                "message": v_res["message"],
                "data": {"remainingAttempts": v_res.get("remainingAttempts", 0)}
            }, status=status_code)

        user = Profile.objects.filter(email=email).first()
        if not user:
            return Response({"success": False, "message": "User not found."}, status=status.HTTP_401_UNAUTHORIZED)

        user.email_verified = True
        user.save(update_fields=["email_verified"])

        admin_user = AdminUser.objects.filter(user_id=user.id).first()
        is_admin = bool(admin_user)
        is_super = bool((admin_user and admin_user.is_super_admin) or user.role == "super_admin")
        resolved_role = "super_admin" if is_super else ("admin" if is_admin else (user.role or "customer"))

        user.is_admin_flag = is_admin
        user.role = resolved_role

        user_details = UserDetail.objects.filter(user_id=user.id).first()

        ip = get_client_ip(request)
        ua = request.META.get("HTTP_USER_AGENT")

        session_info = create_refresh_session(user.id, ip=ip, user_agent=ua, is_admin=is_admin_request(request))
        access_token = sign_access_token(user)

        user_dict = {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "email_verified": user.email_verified,
            "status": user.status,
            "role": resolved_role,
            "gender": user_details.gender if user_details else None,
            "dob": user_details.dob.isoformat() if (user_details and user_details.dob) else None,
            "profile_image_url": user_details.profile_image_url if user_details else None,
        }

        res = Response({
            "success": True,
            "message": "Email verified and login successful.",
            "data": {
                "user": user_dict,
                "accessToken": access_token,
                "expiresIn": 900,
                "session": {
                    "access_token": access_token,
                    "refresh_token": "",
                },
                "isAdmin": is_admin,
            }
        }, status=status.HTTP_200_OK)

        set_refresh_cookie(res, session_info["raw_token"], is_admin=is_admin_request(request), request=request)
        return res

@method_decorator(ratelimit(key='ip', rate='5/m', method='POST', block=True), name='post')
class LoginSendEmailOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data or {}).get("email", "").strip().lower()
        if not email:
            return Response({"success": False, "message": "Email is required."}, status=status.HTTP_400_BAD_REQUEST)

        store_res = store_otp(email, purpose="login")
        if not store_res["success"] or store_res.get("cooldown"):
            ttl = store_res.get("ttl", 30)
            return Response({
                "success": False,
                "message": f"Please wait {ttl} seconds before requesting another OTP.",
                "data": {"remainingCooldown": ttl}
            }, status=status.HTTP_429_TOO_MANY_REQUESTS)

        sent = send_otp_email(email, store_res["otp"], purpose_label="login", background=False)
        if not sent:
            return Response({"success": False, "message": "Failed to dispatch login OTP email. Please try again."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response({"success": True, "message": "Login OTP sent to your registered email."}, status=status.HTTP_200_OK)

@method_decorator(ratelimit(key='ip', rate='5/m', method='POST', block=True), name='post')
class LoginSendMobileOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data or {}).get("email", "").strip().lower()
        if not email:
            return Response({"success": False, "message": "Email is required."}, status=status.HTTP_400_BAD_REQUEST)

        api_key = os.getenv("TWOFACTOR_API_KEY")
        if not api_key:
            return Response({
                "success": False,
                "message": "SMS service is not configured. Please use Email OTP instead."
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        user = Profile.objects.filter(email=email).first()
        if not user or not user.phone:
            return Response({
                "success": False,
                "message": "No registered mobile number found for this account."
            }, status=status.HTTP_400_BAD_REQUEST)

        clean_phone = "".join(filter(str.isdigit, user.phone))
        if len(clean_phone) > 10:
            clean_phone = clean_phone[-10:]

        store_res = store_otp(email, purpose="login_sms")
        if not store_res["success"] or store_res.get("cooldown"):
            ttl = store_res.get("ttl", 30)
            return Response({
                "success": False,
                "message": f"Please wait {ttl} seconds before requesting another OTP.",
                "data": {"remainingCooldown": ttl}
            }, status=status.HTTP_429_TOO_MANY_REQUESTS)

        # Dispatch via 2factor SMS
        try:
            url = f"https://2factor.in/API/V1/{api_key}/SMS/{clean_phone}/{store_res['otp']}/AUTOGEN"
            requests.get(url, timeout=8)
        except Exception as err:
            print(f"[SMS Send Error]: {err}")

        return Response({
            "success": True,
            "message": f"OTP sent to mobile ending with {clean_phone[-4:] if len(clean_phone)>=4 else '****'}"
        }, status=status.HTTP_200_OK)

@method_decorator(ratelimit(key='ip', rate='20/m', method='POST', block=True), name='post')
class RefreshTokenView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        if (request.data and "refreshToken" in request.data) or request.headers.get("x-refresh-token"):
            return Response({
                "success": False,
                "message": "Invalid request: Refresh tokens are accepted exclusively via secure HttpOnly cookie."
            }, status=status.HTTP_400_BAD_REQUEST)

        is_admin_req = is_admin_request(request)
        target_is_admin = is_admin_req
        raw_token = None

        if is_admin_req:
            # Dedicated admin session requested
            raw_token = request.COOKIES.get(ADMIN_COOKIE_NAME)
            # If no dedicated admin cookie, check if an admin/superadmin customer session exists (seamless auto-login)
            if not raw_token:
                candidate_token = request.COOKIES.get(CUSTOMER_COOKIE_NAME)
                if candidate_token:
                    cand_res = rotate_refresh_token(candidate_token, ip=get_client_ip(request), user_agent=request.META.get("HTTP_USER_AGENT"))
                    if cand_res.get("success"):
                        cand_user = cand_res["user"]
                        is_cand_admin = AdminUser.objects.filter(user_id=cand_user.id).exists() or cand_user.role in ("admin", "super_admin")
                        if is_cand_admin:
                            # Auto-bootstrap dedicated admin session so subsequent actions/logouts are independent
                            new_admin_session = create_refresh_session(cand_user.id, ip=get_client_ip(request), user_agent=request.META.get("HTTP_USER_AGENT"), is_admin=True)
                            raw_token = new_admin_session["raw_token"]
        else:
            raw_token = request.COOKIES.get(CUSTOMER_COOKIE_NAME)

        if not raw_token:
            return Response({
                "success": False,
                "code": "COOKIE_MISSING",
                "message": "Authentication required: Refresh token cookie is missing or empty."
            }, status=status.HTTP_401_UNAUTHORIZED)

        ip = get_client_ip(request)
        ua = request.META.get("HTTP_USER_AGENT")

        result = rotate_refresh_token(raw_token, ip=ip, user_agent=ua, is_admin=target_is_admin)
        if not result["success"]:
            res = Response({
                "success": False,
                "code": result.get("reason"),
                "message": "Security alert: Compromised session detected. All sessions terminated." if result.get("reason") == "REPLAY_ATTACK_DETECTED" else "Session expired or invalid. Please log in again."
            }, status=status.HTTP_401_UNAUTHORIZED)
            clear_refresh_cookie(res, is_admin=target_is_admin, request=request)
            return res

        user = result["user"]
        admin_user = AdminUser.objects.filter(user_id=user.id).first()
        is_admin = bool(admin_user)
        is_super = bool((admin_user and admin_user.is_super_admin) or user.role == "super_admin")
        resolved_role = "super_admin" if is_super else ("admin" if is_admin else (user.role or "customer"))

        # If admin client requested refresh but user is not admin, deny and clear
        if target_is_admin and not (is_admin or is_super):
            res = Response({
                "success": False,
                "code": "FORBIDDEN",
                "message": "Access denied: Account does not have administrative privileges."
            }, status=status.HTTP_403_FORBIDDEN)
            clear_refresh_cookie(res, is_admin=True, request=request)
            return res

        user.is_admin_flag = is_admin
        user.role = resolved_role

        user_details = UserDetail.objects.filter(user_id=user.id).first()
        access_token = sign_access_token(user)

        user_dict = {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "email_verified": user.email_verified,
            "status": user.status,
            "role": resolved_role,
            "gender": user_details.gender if user_details else None,
            "dob": user_details.dob.isoformat() if (user_details and user_details.dob) else None,
            "profile_image_url": user_details.profile_image_url if user_details else None,
        }

        res = Response({
            "success": True,
            "message": "Session refreshed successfully.",
            "data": {
                "user": user_dict,
                "accessToken": access_token,
                "expiresIn": 900,
                "session": {
                    "access_token": access_token,
                    "refresh_token": "",
                },
                "isAdmin": is_admin or is_super,
            }
        }, status=status.HTTP_200_OK)

        if not result.get("grace_window") and result.get("new_token"):
            set_refresh_cookie(res, result["new_token"], is_admin=target_is_admin, request=request)

        return res

class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        is_admin_req = is_admin_request(request)
        if is_admin_req:
            raw_token = request.COOKIES.get(ADMIN_COOKIE_NAME)
            if raw_token:
                revoke_session_by_token(raw_token)
            res = Response({
                "success": True,
                "message": "Admin logged out successfully. Session revoked."
            }, status=status.HTTP_200_OK)
            clear_refresh_cookie(res, is_admin=True, request=request)
            return res
        else:
            raw_token = request.COOKIES.get(CUSTOMER_COOKIE_NAME)
            if raw_token:
                revoke_session_by_token(raw_token)
            res = Response({
                "success": True,
                "message": "Logged out successfully. Session revoked."
            }, status=status.HTTP_200_OK)
            clear_refresh_cookie(res, is_admin=False, request=request)
            return res

@method_decorator(ratelimit(key='ip', rate='10/m', method='GET', block=True), name='get')
class CheckAdminView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        raw_uid = request.query_params.get("userId")
        if not raw_uid:
            return Response({
                "success": False,
                "message": "Valid userId is required as a query parameter."
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            uid = int(raw_uid)
        except ValueError:
            return Response({
                "success": False,
                "message": "Valid userId is required as a query parameter."
            }, status=status.HTTP_400_BAD_REQUEST)

        admin = AdminUser.objects.filter(user_id=uid).first()
        return Response({
            "success": True,
            "data": {
                "isAdmin": bool(admin),
                "isSuperAdmin": bool(admin and admin.is_super_admin),
            }
        }, status=status.HTTP_200_OK)

class CheckEmailView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data or {}).get("email", "").strip().lower()
        if not email:
            return Response({"success": False, "message": "Email is required."}, status=status.HTTP_400_BAD_REQUEST)

        exists = Profile.objects.filter(email=email).exists()
        return Response({
            "success": True,
            "exists": exists,
            "message": "Email already registered." if exists else "Email available."
        }, status=status.HTTP_200_OK)

@method_decorator(ratelimit(key='ip', rate='5/m', method='POST', block=True), name='post')
class SendOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data or {}).get("email", "").strip().lower()
        if not email:
            return Response({"success": False, "message": "Email is required."}, status=status.HTTP_400_BAD_REQUEST)

        store_res = store_otp(email, purpose="verification")
        if not store_res["success"] or store_res.get("cooldown"):
            ttl = store_res.get("ttl", 30)
            return Response({
                "success": False,
                "message": f"Please wait {ttl} seconds before requesting another OTP.",
                "data": {"remainingCooldown": ttl}
            }, status=status.HTTP_429_TOO_MANY_REQUESTS)

        sent = send_otp_email(email, store_res["otp"], purpose_label="verification", background=False)
        if not sent:
            return Response({"success": False, "message": "Failed to dispatch OTP email. Please try again."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response({"success": True, "message": "OTP sent successfully to your email."}, status=status.HTTP_200_OK)

class VerifyOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data or {}
        email = data.get("email", "").strip().lower()
        otp = data.get("otp", "").strip()

        if not email or not otp:
            return Response({"success": False, "message": "Email and OTP are required."}, status=status.HTTP_400_BAD_REQUEST)

        result = verify_otp(email, otp, purpose="verification")
        if not result["valid"]:
            status_code = status.HTTP_429_TOO_MANY_REQUESTS if result.get("reason") == "LOCKED_OUT" else status.HTTP_400_BAD_REQUEST
            return Response({
                "success": False,
                "message": result["message"],
                "data": {"remainingAttempts": result.get("remainingAttempts", 0)}
            }, status=status_code)

        return Response({
            "success": True,
            "message": "Email verified successfully.",
            "emailVerified": True
        }, status=status.HTTP_200_OK)

class SendResetOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data or {}).get("email", "").strip().lower()
        if not email:
            return Response({"success": False, "message": "Email is required."}, status=status.HTTP_400_BAD_REQUEST)

        if not Profile.objects.filter(email=email).exists():
            return Response({
                "success": False,
                "message": "No account found with this email address."
            }, status=status.HTTP_404_NOT_FOUND)

        store_res = store_otp(email, purpose="password_reset")
        if not store_res["success"] or store_res.get("cooldown"):
            ttl = store_res.get("ttl", 30)
            return Response({
                "success": False,
                "message": f"Please wait {ttl} seconds before requesting another OTP.",
                "data": {"remainingCooldown": ttl}
            }, status=status.HTTP_429_TOO_MANY_REQUESTS)

        sent = send_otp_email(email, store_res["otp"], purpose_label="password reset", background=False)
        if not sent:
            return Response({"success": False, "message": "Failed to dispatch reset OTP email. Please try again."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response({"success": True, "message": "Reset OTP sent successfully to your email."}, status=status.HTTP_200_OK)

class VerifyResetOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data or {}
        email = data.get("email", "").strip().lower()
        otp = data.get("otp", "").strip()

        if not email or not otp:
            return Response({"success": False, "message": "Email and OTP are required."}, status=status.HTTP_400_BAD_REQUEST)

        v_res = verify_otp(email, otp, purpose="password_reset")
        if not v_res["valid"]:
            status_code = status.HTTP_429_TOO_MANY_REQUESTS if v_res.get("reason") == "LOCKED_OUT" else status.HTTP_400_BAD_REQUEST
            return Response({
                "success": False,
                "message": v_res["message"],
                "data": {"remainingAttempts": v_res.get("remainingAttempts", 0)}
            }, status=status_code)

        profile = Profile.objects.filter(email=email).first()
        if not profile:
            return Response({"success": False, "message": "No account found with this email address."}, status=status.HTTP_404_NOT_FOUND)

        reset_token = sign_password_reset_token(profile)
        return Response({
            "success": True,
            "message": "OTP verified successfully. You may now reset your password.",
            "data": {
                "resetToken": reset_token,
                "email": profile.email
            }
        }, status=status.HTTP_200_OK)

class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data or {}
        reset_token = data.get("resetToken")
        password = data.get("password") or data.get("newPassword")

        if not reset_token or not isinstance(reset_token, str) or not reset_token.strip():
            return Response({
                "success": False,
                "message": "Password reset token is required. Please verify your OTP first."
            }, status=status.HTTP_400_BAD_REQUEST)

        v_res = verify_password_reset_token(reset_token)
        if not v_res["valid"]:
            return Response({
                "success": False,
                "message": v_res.get("error") or "Invalid or expired password reset token."
            }, status=status.HTTP_401_UNAUTHORIZED)

        if not password or len(password) < 6:
            return Response({
                "success": False,
                "message": "New password must be at least 6 characters."
            }, status=status.HTTP_400_BAD_REQUEST)

        consume_password_reset_token(reset_token)

        user_id = v_res["payload"]["userId"]
        hashed = hash_pw(password)

        Profile.objects.filter(id=user_id).update(password_hash=hashed)
        revoke_all_user_sessions(user_id)

        print(f"🔒 [Auth] Password successfully reset for user {user_id}. All previous refresh sessions revoked.")
        return Response({
            "success": True,
            "message": "Password reset successfully. Please log in with your new password."
        }, status=status.HTTP_200_OK)

