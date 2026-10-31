from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import Brand
from utils.slugify_utils import slugify

class AdminBrandListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        brands = Brand.objects.all().order_by("name")
        data = [{"id": b.id, "name": b.name, "slug": b.slug, "logoUrl": b.logo_url, "isActive": b.is_active} for b in brands]
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def post(self, request):
        body = request.data or {}
        name = body.get("name", "").strip()
        slug_val = body.get("slug") or slugify(name)
        b = Brand.objects.create(name=name, slug=slug_val, logo_url=body.get("logoUrl"), is_active=bool(body.get("isActive", True)))
        return Response({"success": True, "data": {"id": b.id, "name": b.name}}, status=status.HTTP_201_CREATED)

class AdminBrandDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def put(self, request, pk):
        b = Brand.objects.filter(id=pk).first()
        if not b: return Response({"success": False, "message": "Brand not found."}, status=status.HTTP_404_NOT_FOUND)
        body = request.data or {}
        if "name" in body: b.name = body["name"]
        if "slug" in body: b.slug = body["slug"]
        if "logoUrl" in body: b.logo_url = body["logoUrl"]
        if "isActive" in body: b.is_active = bool(body["isActive"])
        b.save()
        return Response({"success": True, "message": "Brand updated."}, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        b = Brand.objects.filter(id=pk).first()
        if not b: return Response({"success": False, "message": "Brand not found."}, status=status.HTTP_404_NOT_FOUND)
        b.delete()
        return Response({"success": True, "message": "Brand deleted."}, status=status.HTTP_200_OK)

