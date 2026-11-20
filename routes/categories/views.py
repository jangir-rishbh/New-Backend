import time
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from django.db.models import Count
from db.models import Category, Product
from config.product_cache import (
    KEYS,
    get_catalog_version,
    get_cache_settings,
    get_cache,
    set_cache,
    record_cache_activity,
)

class CategoryTreeListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        t0 = time.time()
        catalog_version = get_catalog_version()
        cache_key = KEYS.categoriesTree(catalog_version)
        settings_cache = get_cache_settings()

        # 1. Try Redis cache first
        cached = get_cache(cache_key)
        if cached is not None:
            elapsed_ms = (time.time() - t0) * 1000
            record_cache_activity(
                event_type="HIT",
                endpoint="/api/categories",
                response_time_ms=elapsed_ms,
                status="cached",
                details="Categories taxonomy tree served from Redis cache."
            )
            return Response(cached, status=status.HTTP_200_OK)

        # 2. Cache miss -> query DB
        try:
            all_cats = Category.objects.filter(is_active=True).order_by("sort_order")

            # Product counts map
            product_counts = (
                Product.objects.filter(category__isnull=False)
                .values("category_id")
                .annotate(total=Count("id"))
            )
            count_map = {p["category_id"]: p["total"] for p in product_counts}

            categories = []
            for c in all_cats:
                categories.append({
                    "id": c.id,
                    "name": c.name,
                    "slug": c.slug,
                    "description": c.description or None,
                    "imageUrl": c.image_url or None,
                    "image_url": c.image_url or None,
                    "parentId": c.parent_id if c.parent_id else None,
                    "parent_id": c.parent_id if c.parent_id else None,
                    "sortOrder": c.sort_order,
                    "sort_order": c.sort_order,
                    "showOnHome": c.show_on_home,
                    "show_on_home": c.show_on_home,
                    "isActive": c.is_active,
                    "is_active": c.is_active,
                    "products": count_map.get(c.id, 0),
                    "product_count": count_map.get(c.id, 0),
                })

            # Fast lookup map to compute level and breadcrumb path
            cat_by_id = {c["id"]: c for c in categories}
            for c in categories:
                chain = [c["name"]]
                curr = c
                lvl = 1
                while curr.get("parentId") and curr["parentId"] in cat_by_id:
                    curr = cat_by_id[curr["parentId"]]
                    chain.append(curr["name"])
                    lvl += 1
                c["level"] = lvl
                c["path"] = " > ".join(reversed(chain))

            # Recursive 3-level tree builder
            def build_tree_node(cat_item):
                node = dict(cat_item)
                kids = [c for c in categories if c["parentId"] == node["id"]]
                node_children = [build_tree_node(k) for k in kids]
                node["children"] = node_children
                sub_products = sum(k.get("totalProducts", k.get("products", 0)) for k in node_children)
                node["totalProducts"] = node["products"] + sub_products
                return node

            roots = [c for c in categories if c["parentId"] is None]
            tree = [build_tree_node(r) for r in roots]

            response_data = {
                "success": True,
                "data": tree,
                "categories": tree,
                "all": categories,
            }

            # 3. Store in Redis
            ttl = settings_cache.get("categories", 1800)
            set_cache(cache_key, response_data, ttl=ttl)

            elapsed_ms = (time.time() - t0) * 1000
            record_cache_activity(
                event_type="MISS",
                endpoint="/api/categories",
                response_time_ms=elapsed_ms,
                status="computed",
                details="Categories taxonomy tree computed from DB and cached."
            )

            return Response(response_data, status=status.HTTP_200_OK)
        except Exception as err:
            return Response({
                "success": False,
                "message": f"Failed to fetch categories: {str(err)}",
                "data": [],
                "categories": [],
                "all": []
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class CategoryDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        t0 = time.time()
        clean_slug = str(slug).strip().lower()
        catalog_version = get_catalog_version()
        cache_key = f"{KEYS.category(catalog_version, clean_slug)}"
        settings_cache = get_cache_settings()

        cached = get_cache(cache_key)
        if cached is not None:
            elapsed_ms = (time.time() - t0) * 1000
            record_cache_activity(
                event_type="HIT",
                endpoint=f"/api/categories/{clean_slug}",
                response_time_ms=elapsed_ms,
                status="cached",
                details=f"Category '{clean_slug}' served from Redis cache."
            )
            return Response(cached, status=status.HTTP_200_OK)

        cat = Category.objects.filter(slug=clean_slug).first()
        if not cat:
            return Response({"success": False, "message": "Category not found."}, status=status.HTTP_404_NOT_FOUND)

        children_qs = Category.objects.filter(parent=cat, is_active=True).order_by("sort_order")
        children = [
            {
                "id": c.id,
                "name": c.name,
                "slug": c.slug,
                "description": c.description,
                "imageUrl": c.image_url,
                "image_url": c.image_url,
                "parentId": c.parent_id,
                "parent_id": c.parent_id,
                "sortOrder": c.sort_order,
                "sort_order": c.sort_order,
                "showOnHome": c.show_on_home,
                "show_on_home": c.show_on_home,
                "isActive": c.is_active,
                "is_active": c.is_active,
            }
            for c in children_qs
        ]

        data = {
            "id": cat.id,
            "name": cat.name,
            "slug": cat.slug,
            "description": cat.description,
            "imageUrl": cat.image_url,
            "image_url": cat.image_url,
            "parentId": cat.parent_id,
            "parent_id": cat.parent_id,
            "sortOrder": cat.sort_order,
            "sort_order": cat.sort_order,
            "showOnHome": cat.show_on_home,
            "show_on_home": cat.show_on_home,
            "isActive": cat.is_active,
            "is_active": cat.is_active,
            "children": children,
        }

        response_data = {"success": True, "data": data}
        ttl = settings_cache.get("categories", 1800)
        set_cache(cache_key, response_data, ttl=ttl)

        elapsed_ms = (time.time() - t0) * 1000
        record_cache_activity(
            event_type="MISS",
            endpoint=f"/api/categories/{clean_slug}",
            response_time_ms=elapsed_ms,
            status="computed",
            details=f"Category '{clean_slug}' computed from DB and cached."
        )

        return Response(response_data, status=status.HTTP_200_OK)
