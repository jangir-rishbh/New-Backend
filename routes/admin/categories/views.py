from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import Category
from utils.slugify_utils import slugify
from config.product_cache import invalidate_catalog_cache, invalidate_categories_cache

class AdminCategoryListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        cats = Category.objects.all().order_by("sort_order")
        data = [{
            "id": c.id, "name": c.name, "slug": c.slug, "description": c.description,
            "imageUrl": c.image_url, "parentId": c.parent_id, "sortOrder": c.sort_order,
            "showOnHome": c.show_on_home, "isActive": c.is_active
        } for c in cats]
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def post(self, request):
        body = request.data or {}
        name = body.get("name", "").strip()
        slug_val = body.get("slug") or slugify(name)
        c = Category.objects.create(
            name=name,
            slug=slug_val,
            description=body.get("description"),
            image_url=body.get("imageUrl") or body.get("image_url"),
            parent_id=body.get("parentId"),
            sort_order=int(body.get("sortOrder") or 0),
            show_on_home=bool(body.get("showOnHome", False)),
            is_active=bool(body.get("isActive", True))
        )
        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "data": {"id": c.id, "name": c.name, "slug": c.slug}}, status=status.HTTP_201_CREATED)

class AdminCategoryDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request, pk):
        c = Category.objects.filter(id=pk).first()
        if not c:
            return Response({"success": False, "message": "Category not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"success": True, "data": {"id": c.id, "name": c.name, "slug": c.slug}}, status=status.HTTP_200_OK)

    def put(self, request, pk):
        c = Category.objects.filter(id=pk).first()
        if not c:
            return Response({"success": False, "message": "Category not found."}, status=status.HTTP_404_NOT_FOUND)
        body = request.data or {}
        if "name" in body: c.name = body["name"]
        if "slug" in body: c.slug = body["slug"]
        if "description" in body: c.description = body["description"]
        if "imageUrl" in body: c.image_url = body["imageUrl"]
        if "parentId" in body: c.parent_id = body["parentId"]
        if "sortOrder" in body: c.sort_order = int(body["sortOrder"])
        if "showOnHome" in body: c.show_on_home = bool(body["showOnHome"])
        if "isActive" in body: c.is_active = bool(body["isActive"])
        c.save()
        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Category updated."}, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        c = Category.objects.filter(id=pk).first()
        if not c:
            return Response({"success": False, "message": "Category not found."}, status=status.HTTP_404_NOT_FOUND)
        c.delete()
        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Category deleted."}, status=status.HTTP_200_OK)

