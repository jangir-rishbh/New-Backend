from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import Variable, VariableValue, CategoryVariable, Category
from config.product_cache import invalidate_catalog_cache, invalidate_categories_cache

class AdminVariableListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        vars_qs = Variable.objects.all().prefetch_related("values").order_by("name")

        # Pre-fetch category variables links for accurate usage count and category names
        cat_links = CategoryVariable.objects.select_related("category").all()
        cat_map_by_var = {}
        for link in cat_links:
            if link.category:
                cat_map_by_var.setdefault(link.variable_id, []).append({
                    "id": link.category.id,
                    "name": link.category.name,
                })

        data = []
        for v in vars_qs:
            vals = [
                {
                    "id": val.id,
                    "label": val.label,
                    "value": val.value or val.label.lower(),
                    "colorHex": val.color_hex,
                    "color_hex": val.color_hex,
                    "sortOrder": val.sort_order,
                }
                for val in v.values.all().order_by("sort_order", "id")
            ]
            used_cats = cat_map_by_var.get(v.id, [])
            data.append({
                "id": v.id,
                "name": v.name,
                "variableType": v.variable_type or "custom",
                "variable_type": v.variable_type or "custom",
                "unitSystem": v.unit_system,
                "unit_system": v.unit_system,
                "displayType": v.display_type or "buttons",
                "display_type": v.display_type or "buttons",
                "isActive": bool(v.is_active),
                "is_active": bool(v.is_active),
                "values": vals,
                "count": len(vals),
                "categoriesUsedCount": len(used_cats),
                "categories_used_count": len(used_cats),
                "categoriesUsed": used_cats,
            })
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def post(self, request):
        body = request.data or {}
        name = body.get("name", "").strip()
        if not name:
            return Response({"success": False, "message": "Variable name required."}, status=status.HTTP_400_BAD_REQUEST)
        
        v = Variable.objects.create(
            name=name,
            variable_type=body.get("variableType") or body.get("variable_type") or "custom",
            unit_system=body.get("unitSystem") or body.get("unit_system"),
            display_type=body.get("displayType") or body.get("display_type") or "buttons",
            is_active=bool(body.get("isActive", body.get("is_active", True))),
        )
        for idx, val in enumerate(body.get("values", [])):
            lbl = val.get("label", "").strip()
            if not lbl:
                continue
            VariableValue.objects.create(
                variable=v,
                label=lbl,
                value=val.get("value") or lbl.lower(),
                color_hex=val.get("colorHex") or val.get("color_hex"),
                sort_order=val.get("sortOrder", idx)
            )
        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "data": {"id": v.id, "name": v.name}}, status=status.HTTP_201_CREATED)

class AdminVariableDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def put(self, request, pk):
        v = Variable.objects.filter(id=pk).first()
        if not v:
            return Response({"success": False, "message": "Variable not found."}, status=status.HTTP_404_NOT_FOUND)
        body = request.data or {}
        if "name" in body:
            v.name = body["name"].strip()
        if "variableType" in body or "variable_type" in body:
            v.variable_type = body.get("variableType") or body.get("variable_type")
        if "unitSystem" in body or "unit_system" in body:
            v.unit_system = body.get("unitSystem") or body.get("unit_system")
        if "displayType" in body or "display_type" in body:
            v.display_type = body.get("displayType") or body.get("display_type")
        if "isActive" in body or "is_active" in body:
            v.is_active = bool(body.get("isActive", body.get("is_active")))
        v.save()

        if "values" in body:
            v.values.all().delete()
            for idx, val in enumerate(body["values"]):
                lbl = val.get("label", "").strip()
                if not lbl:
                    continue
                VariableValue.objects.create(
                    variable=v,
                    label=lbl,
                    value=val.get("value") or lbl.lower(),
                    color_hex=val.get("colorHex") or val.get("color_hex"),
                    sort_order=val.get("sortOrder", idx)
                )
        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Variable updated."}, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        v = Variable.objects.filter(id=pk).first()
        if not v:
            return Response({"success": False, "message": "Variable not found."}, status=status.HTTP_404_NOT_FOUND)
        v.delete()
        invalidate_categories_cache()
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Variable deleted."}, status=status.HTTP_200_OK)

