import re
import bcrypt
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.authenticate import IsAuthenticatedCustom
from db.models import Profile, UserDetail
from utils.refresh_token import revoke_all_user_sessions
from config.cloudinary_config import upload_image

PASSWORD_POLICY_REGEX = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{8,}$")

def hash_pw(plain: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(plain.encode("utf-8"), salt).decode("utf-8")

def check_pw(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False

class ProfileDetailView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def get(self, request, email):
        requested_email = (email or "").strip().lower()
        user = request.user

        if user.email.lower() != requested_email and not getattr(user, "is_admin_flag", False):
            return Response({
                "success": False,
                "message": "Forbidden: You are not authorized to view another user's profile."
            }, status=status.HTTP_403_FORBIDDEN)

        profile = Profile.objects.filter(email=requested_email).first()
        if not profile:
            return Response({"success": False, "message": "Profile not found."}, status=status.HTTP_404_NOT_FOUND)

        details = UserDetail.objects.filter(user_id=profile.id).first()

        data = {
            "id": profile.id,
            "full_name": profile.full_name,
            "email": profile.email,
            "phone": profile.phone,
            "email_verified": profile.email_verified,
            "status": profile.status,
            "role": profile.role,
            "last_login_at": profile.last_login_at.isoformat() if profile.last_login_at else None,
            "created_at": profile.created_at.isoformat(),
            "gender": details.gender if details else None,
            "dob": details.dob.isoformat() if (details and details.dob) else None,
            "profile_image_url": details.profile_image_url if details else None,
        }

        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def put(self, request, email):
        requested_email = (email or "").strip().lower()
        user = request.user

        if user.email.lower() != requested_email and not getattr(user, "is_admin_flag", False):
            return Response({
                "success": False,
                "message": "Forbidden: You are not authorized to edit another user's profile."
            }, status=status.HTTP_403_FORBIDDEN)

        profile = Profile.objects.filter(email=requested_email).first()
        if not profile:
            return Response({"success": False, "message": "Profile not found."}, status=status.HTTP_404_NOT_FOUND)

        body = request.data or {}
        full_name = body.get("fullName") or body.get("full_name")
        phone = body.get("phone")
        gender = body.get("gender")
        dob = body.get("dob")
        profile_image_url = body.get("profileImage") or body.get("profile_image_url")

        if full_name is not None:
            profile.full_name = str(full_name).strip()
        if phone is not None:
            profile.phone = str(phone).strip()
        profile.save()

        details, _ = UserDetail.objects.get_or_create(user=profile)
        if gender is not None:
            details.gender = gender or None
        if dob is not None:
            details.dob = dob or None
        if profile_image_url is not None:
            details.profile_image_url = profile_image_url or None
        details.save()

        data = {
            "id": profile.id,
            "full_name": profile.full_name,
            "email": profile.email,
            "phone": profile.phone,
            "email_verified": profile.email_verified,
            "status": profile.status,
            "role": profile.role,
            "gender": details.gender,
            "dob": details.dob.isoformat() if details.dob else None,
            "profile_image_url": details.profile_image_url,
        }

        return Response({
            "success": True,
            "message": "Profile updated successfully.",
            "data": data
        }, status=status.HTTP_200_OK)

class ProfileImageUploadView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def post(self, request, email):
        requested_email = (email or "").strip().lower()
        user = request.user

        if user.email.lower() != requested_email and not getattr(user, "is_admin_flag", False):
            return Response({
                "success": False,
                "message": "Forbidden: You are not authorized to upload an avatar for another user."
            }, status=status.HTTP_403_FORBIDDEN)

        profile = Profile.objects.filter(email=requested_email).first()
        if not profile:
            return Response({"success": False, "message": "Profile not found."}, status=status.HTTP_404_NOT_FOUND)

        file_obj = request.FILES.get("image") or request.FILES.get("file")
        if not file_obj:
            return Response({"success": False, "message": "No image file provided."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            upload_res = upload_image(file_obj, folder="mababa-profiles")
            secure_url = upload_res.get("secure_url") or upload_res.get("url")

            details, _ = UserDetail.objects.get_or_create(user=profile)
            details.profile_image_url = secure_url
            details.save()

            return Response({
                "success": True,
                "message": "Profile image uploaded successfully.",
                "data": {"profile_image_url": secure_url}
            }, status=status.HTTP_200_OK)
        except Exception as err:
            return Response({
                "success": False,
                "message": f"Upload failed: {str(err)}"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class ProfileChangePasswordView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def post(self, request, email):
        requested_email = (email or "").strip().lower()
        user = request.user

        if user.email.lower() != requested_email and not getattr(user, "is_admin_flag", False):
            return Response({
                "success": False,
                "message": "Forbidden: You are not authorized to change another user's password."
            }, status=status.HTTP_403_FORBIDDEN)

        profile = Profile.objects.filter(email=requested_email).first()
        if not profile:
            return Response({"success": False, "message": "Profile not found."}, status=status.HTTP_404_NOT_FOUND)

        body = request.data or {}
        current_password = body.get("currentPassword") or body.get("current_password")
        new_password = body.get("newPassword") or body.get("new_password")

        if not current_password or not new_password:
            return Response({
                "success": False,
                "message": "Both currentPassword and newPassword are required."
            }, status=status.HTTP_400_BAD_REQUEST)

        if not check_pw(current_password, profile.password_hash):
            return Response({
                "success": False,
                "message": "Incorrect current password."
            }, status=status.HTTP_400_BAD_REQUEST)

        if len(new_password) < 8 or not PASSWORD_POLICY_REGEX.match(new_password):
            return Response({
                "success": False,
                "message": "Password must be at least 8 characters long, include uppercase, lowercase, a number, and a special character."
            }, status=status.HTTP_400_BAD_REQUEST)

        hashed = hash_pw(new_password)
        profile.password_hash = hashed
        profile.save(update_fields=["password_hash"])

        # Revoke all active sessions on password change
        revoke_all_user_sessions(profile.id)

        return Response({
            "success": True,
            "message": "Password changed successfully. All sessions revoked."
        }, status=status.HTTP_200_OK)

