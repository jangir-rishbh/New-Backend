import os
import time
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
import cloudinary.utils
from middlewares.require_admin import IsAdminUserStrict
from config.cloudinary_config import configure_cloudinary, upload_image


class AdminUploadSignatureView(APIView):
    """
    Generates a secure, short-lived signed signature for direct client-to-Cloudinary upload.
    Enables large (up to 20MB) high-resolution image uploads directly from browser to Cloudinary CDN,
    completely bypassing Vercel Serverless 4.5MB payload limits (0% HTTP 413 error).
    Strictly restricted to verified administrators.
    """
    permission_classes = [IsAdminUserStrict]

    def post(self, request):
        try:
            configure_cloudinary()
            timestamp = int(time.time())
            folder = request.data.get("folder") or "mababa-catalog/products"

            api_secret = getattr(settings, "CLOUDINARY_API_SECRET", None) or os.getenv("CLOUDINARY_API_SECRET", "")
            api_key = getattr(settings, "CLOUDINARY_API_KEY", None) or os.getenv("CLOUDINARY_API_KEY", "")
            cloud_name = getattr(settings, "CLOUDINARY_CLOUD_NAME", None) or os.getenv("CLOUDINARY_CLOUD_NAME", "")

            if not api_secret or not api_key or not cloud_name:
                return Response({
                    "success": False,
                    "message": "Cloudinary credentials not configured on server."
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

            params_to_sign = {
                "folder": folder,
                "timestamp": timestamp,
            }
            signature = cloudinary.utils.api_sign_request(params_to_sign, api_secret)

            return Response({
                "success": True,
                "data": {
                    "signature": signature,
                    "timestamp": timestamp,
                    "apiKey": api_key,
                    "cloudName": cloud_name,
                    "folder": folder,
                    "uploadUrl": f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload",
                }
            }, status=status.HTTP_200_OK)
        except Exception as err:
            return Response({
                "success": False,
                "message": f"Failed to generate upload signature: {str(err)}"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdminUploadImageView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request):
        file_obj = request.FILES.get("image") or request.FILES.get("file")
        if not file_obj:
            return Response({"success": False, "message": "No file uploaded."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            if hasattr(file_obj, "seek"):
                file_obj.seek(0)
            up_res = upload_image(file_obj, folder="mababa-catalog")
            url = up_res.get("secure_url") or up_res.get("url") if isinstance(up_res, dict) else None
            if not url:
                raise ValueError(f"Cloudinary did not return a valid URL: {up_res}")
            return Response({
                "success": True,
                "url": url,
                "imageUrl": url,
                "data": {
                    "url": url,
                    "imageUrl": url,
                }
            }, status=status.HTTP_200_OK)
        except Exception as err:
            import traceback
            traceback.print_exc()
            return Response({"success": False, "message": f"Upload failed: {str(err)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

