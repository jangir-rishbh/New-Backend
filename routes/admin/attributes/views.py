from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import Attribute, AttributeValue, CategoryAttribute, Category
from utils.slugify_utils import slugify
from config.product_cache import invalidate_catalog_cache, invalidate_categories_cache

class AdminAttributeListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        attrs_qs = Attribute.objects.all().prefetch_related("values").order_by("sort_order", "name")

        # Pre-fetch category attributes links for accurate usage count
        cat_links = CategoryAttribute.objects.select_related("category").all()
        cat_map_by_attr = {}
        for link in cat_links:
            if link.category:
                cat_map_by_attr.setdefault(link.attribute_id, []).append({
                    "id": link.category.id,
                    "name": link.category.name,
                })

        data = []
        for attr in attrs_qs:
            vals = [
                {
                    "id": val.id,
                    "label": val.label,
                    "value": val.value,
                    "sortOrder": val.sort_order,
                    "isActive": bool(val.is_active),
                }
                for val in attr.values.all().order_by("sort_order", "id")
            ]
            used_cats = cat_map_by_attr.get(attr.id, [])
            data.append({
                "id": attr.id,
                "name": attr.name,
                "slug": attr.slug,
                "scope": getattr(attr, "scope", "product") or "product",
                "inputType": attr.input_type or "select",
                "input_type": attr.input_type or "select",
                "displayType": attr.display_type or "dropdown",
                "display_type": attr.display_type or "dropdown",
                "allowCustom": bool(attr.allow_custom),
                "allow_custom": bool(attr.allow_custom),
                "isActive": bool(attr.is_active),
                "is_active": bool(attr.is_active),
                "sortOrder": attr.sort_order,
                "sort_order": attr.sort_order,
                "valuesCount": len(vals),
                "values": vals,
                "categoriesUsedCount": len(used_cats),
                "categories_used_count": len(used_cats),
                "categoriesUsed": used_cats,
            })
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def post(self, request):
        body = request.data or {}
        name = body.get("name", "").strip()
        if not name:
            return Response({"success": False, "message": "Attribute name is required."}, status=status.HTTP_400_BAD_REQUEST)

        raw_slug = body.get("slug", "").strip()
        slug_val = raw_slug if raw_slug else slugify(name)

        if Attribute.objects.filter(slug=slug_val).exists():
            return Response({"success": False, "message": f"Attribute with slug '{slug_val}' already exists."}, status=status.HTTP_400_BAD_REQUEST)

        attr = Attribute.objects.create(
            name=name,
            slug=slug_val,
            input_type=body.get("inputType") or body.get("input_type") or "select",
            display_type=body.get("displayType") or body.get("display_type") or "dropdown",
            allow_custom=bool(body.get("allowCustom", body.get("allow_custom", True))),
            is_active=bool(body.get("isActive", body.get("is_active", True))),
            sort_order=int(body.get("sortOrder") or body.get("sort_order") or 0),
            scope=body.get("scope", "product"),
        )

        values_payload = body.get("values", [])
        for idx, val in enumerate(values_payload):
            lbl = val.get("label", "").strip()
            if not lbl:
                continue
            val_code = val.get("value") or slugify(lbl)
            AttributeValue.objects.create(
                attribute=attr,
                label=lbl,
                value=val_code,
                sort_order=val.get("sortOrder", idx),
                is_active=bool(val.get("isActive", True)),
            )

        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "data": {"id": attr.id, "name": attr.name, "slug": attr.slug}}, status=status.HTTP_201_CREATED)


class AdminAttributeDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request, pk):
        attr = Attribute.objects.filter(id=pk).prefetch_related("values").first()
        if not attr:
            return Response({"success": False, "message": "Attribute not found."}, status=status.HTTP_404_NOT_FOUND)
        vals = [
            {
                "id": val.id,
                "label": val.label,
                "value": val.value,
                "sortOrder": val.sort_order,
                "isActive": bool(val.is_active),
            }
            for val in attr.values.all().order_by("sort_order", "id")
        ]
        data = {
            "id": attr.id,
            "name": attr.name,
            "slug": attr.slug,
            "scope": getattr(attr, "scope", "product") or "product",
            "inputType": attr.input_type,
            "displayType": attr.display_type,
            "allowCustom": bool(attr.allow_custom),
            "isActive": bool(attr.is_active),
            "sortOrder": attr.sort_order,
            "values": vals,
        }
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def put(self, request, pk):
        attr = Attribute.objects.filter(id=pk).first()
        if not attr:
            return Response({"success": False, "message": "Attribute not found."}, status=status.HTTP_404_NOT_FOUND)

        body = request.data or {}
        if "name" in body:
            attr.name = body["name"].strip()
        if "slug" in body and body["slug"].strip():
            attr.slug = body["slug"].strip()
        if "inputType" in body or "input_type" in body:
            attr.input_type = body.get("inputType") or body.get("input_type")
        if "displayType" in body or "display_type" in body:
            attr.display_type = body.get("displayType") or body.get("display_type")
        if "allowCustom" in body or "allow_custom" in body:
            attr.allow_custom = bool(body.get("allowCustom", body.get("allow_custom")))
        if "isActive" in body or "is_active" in body:
            attr.is_active = bool(body.get("isActive", body.get("is_active")))
        if "sortOrder" in body or "sort_order" in body:
            attr.sort_order = int(body.get("sortOrder") or body.get("sort_order") or 0)
        if "scope" in body:
            attr.scope = body["scope"]
        attr.save()

        if "values" in body and isinstance(body["values"], list):
            attr.values.all().delete()
            for idx, val in enumerate(body["values"]):
                lbl = val.get("label", "").strip()
                if not lbl:
                    continue
                val_code = val.get("value") or slugify(lbl)
                AttributeValue.objects.create(
                    attribute=attr,
                    label=lbl,
                    value=val_code,
                    sort_order=val.get("sortOrder", idx),
                    is_active=bool(val.get("isActive", True)),
                )

        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Attribute updated."}, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        attr = Attribute.objects.filter(id=pk).first()
        if not attr:
            return Response({"success": False, "message": "Attribute not found."}, status=status.HTTP_404_NOT_FOUND)
        attr.delete()
        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Attribute deleted."}, status=status.HTTP_200_OK)
