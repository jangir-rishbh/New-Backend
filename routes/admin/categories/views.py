from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Count
from middlewares.require_admin import IsAdminUserStrict
from db.models import Category, Product, CategoryVariable, Variable, CategoryAttribute, Attribute
from utils.slugify_utils import slugify
from config.product_cache import invalidate_catalog_cache, invalidate_categories_cache

class AdminCategoryListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        cats = Category.objects.all().order_by("sort_order")
        cat_map = {c.id: c for c in cats}

        # Product counts map
        product_counts = (
            Product.objects.filter(category__isnull=False)
            .values("category_id")
            .annotate(total=Count("id"))
        )
        count_map = {p["category_id"]: p["total"] for p in product_counts}

        # Children counts map
        child_count_map = {}
        for c in cats:
            if c.parent_id:
                child_count_map[c.parent_id] = child_count_map.get(c.parent_id, 0) + 1

        # Category Variables mapping
        cat_var_links = CategoryVariable.objects.select_related("variable").all()
        cat_var_map = {}
        for link in cat_var_links:
            if link.variable:
                cat_var_map.setdefault(link.category_id, []).append({
                    "id": link.variable.id,
                    "name": link.variable.name,
                    "type": getattr(link.variable, "variable_type", "custom"),
                })

        # Category Attributes mapping
        cat_attr_links = CategoryAttribute.objects.select_related("attribute").all()
        cat_attr_map = {}
        for link in cat_attr_links:
            if link.attribute:
                cat_attr_map.setdefault(link.category_id, []).append({
                    "id": link.attribute.id,
                    "name": link.attribute.name,
                    "slug": link.attribute.slug,
                    "scope": getattr(link.attribute, "scope", "product") or "product",
                    "inputType": link.attribute.input_type,
                    "displayType": link.attribute.display_type,
                })

        data = []
        for c in cats:
            chain = [c.name]
            curr = c
            lvl = 1
            while curr.parent_id and curr.parent_id in cat_map:
                curr = cat_map[curr.parent_id]
                chain.append(curr.name)
                lvl += 1
            
            assigned_vars = cat_var_map.get(c.id, [])
            var_ids = [v["id"] for v in assigned_vars]

            assigned_attrs = cat_attr_map.get(c.id, [])
            attr_ids = [a["id"] for a in assigned_attrs]

            data.append({
                "id": c.id, "name": c.name, "slug": c.slug, "description": c.description,
                "imageUrl": c.image_url, "parentId": c.parent_id, "sortOrder": c.sort_order,
                "showOnHome": c.show_on_home, "isActive": c.is_active,
                "products": count_map.get(c.id, 0),
                "children": child_count_map.get(c.id, 0),
                "level": lvl,
                "path": " > ".join(reversed(chain)),
                "parentName": cat_map[c.parent_id].name if c.parent_id in cat_map else None,
                "variableIds": var_ids,
                "variables": assigned_vars,
                "attributeIds": attr_ids,
                "attributes": assigned_attrs,
            })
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
        if "variableIds" in body and isinstance(body["variableIds"], list):
            for var_id in body["variableIds"]:
                CategoryVariable.objects.create(category_id=c.id, variable_id=var_id)

        if "attributeIds" in body and isinstance(body["attributeIds"], list):
            for attr_id in body["attributeIds"]:
                CategoryAttribute.objects.create(category_id=c.id, attribute_id=attr_id)

        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "data": {"id": c.id, "name": c.name, "slug": c.slug}}, status=status.HTTP_201_CREATED)

class AdminCategoryDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request, pk):
        c = Category.objects.filter(id=pk).first()
        if not c:
            return Response({"success": False, "message": "Category not found."}, status=status.HTTP_404_NOT_FOUND)
        var_ids = list(CategoryVariable.objects.filter(category_id=c.id).values_list("variable_id", flat=True))
        attr_ids = list(CategoryAttribute.objects.filter(category_id=c.id).values_list("attribute_id", flat=True))
        return Response({"success": True, "data": {
            "id": c.id, "name": c.name, "slug": c.slug,
            "variableIds": var_ids, "attributeIds": attr_ids
        }}, status=status.HTTP_200_OK)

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

        if "variableIds" in body and isinstance(body["variableIds"], list):
            CategoryVariable.objects.filter(category_id=c.id).delete()
            for var_id in body["variableIds"]:
                CategoryVariable.objects.create(category_id=c.id, variable_id=var_id)

        if "attributeIds" in body and isinstance(body["attributeIds"], list):
            CategoryAttribute.objects.filter(category_id=c.id).delete()
            for attr_id in body["attributeIds"]:
                CategoryAttribute.objects.create(category_id=c.id, attribute_id=attr_id)

        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Category updated."}, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        c = Category.objects.filter(id=pk).first()
        if not c:
            return Response({"success": False, "message": "Category not found."}, status=status.HTTP_404_NOT_FOUND)

        # Safety Check: Prevent deletion if category has subcategories
        child_count = Category.objects.filter(parent_id=pk).count()
        if child_count > 0:
            return Response({
                "success": False,
                "message": f"Category cannot be deleted because it contains {child_count} subcategories. Please delete or move them first."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Safety Check: Prevent deletion if category has products
        prod_count = Product.objects.filter(category_id=pk).count()
        if prod_count > 0:
            return Response({
                "success": False,
                "message": f"Category cannot be deleted because {prod_count} products are assigned to it. Please reassign products first."
            }, status=status.HTTP_400_BAD_REQUEST)

        c.delete()
        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Category deleted."}, status=status.HTTP_200_OK)

