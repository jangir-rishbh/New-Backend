from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from config.cloudinary_config import upload_image

class AdminUploadImageView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request):
        file_obj = request.FILES.get("image") or request.FILES.get("file")
        if not file_obj:
            return Response({"success": False, "message": "No file uploaded."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            up_res = upload_image(file_obj, folder="mababa-catalog")
            url = up_res.get("secure_url") or up_res.get("url")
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
            return Response({"success": False, "message": f"Upload failed: {str(err)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

