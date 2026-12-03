import time
import math
import hashlib
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from django.db.models import F, Q

import logging
from db.models import Product, ProductInventory, Category

logger = logging.getLogger(__name__)
from config.product_cache import (
    KEYS,
    get_catalog_version,
    get_cache_settings,
    get_cache,
    set_cache,
    record_cache_activity,
)
from utils.product_helpers import (
    to_api_product,
    to_listing_api_product,
    fetch_variants_by_product_ids,
    fetch_listing_variants_by_product_ids,
    fetch_product_metadata_map,
    fetch_delivery_flags_by_product_ids,
)

def normalize_listing_query(query_params):
    pairs = []
    for k in sorted(query_params.keys()):
        val = query_params.get(k)
        if val is not None and val != "":
            pairs.append(f"{k.lower().strip()}={str(val).lower().strip()}")
    joined = "&".join(pairs)
    if not joined:
        return "all"
    if len(joined) <= 64 and joined.replace("=", "").replace("&", "").replace("-", "").replace("_", "").isalnum():
        return joined
    return hashlib.md5(joined.encode("utf-8")).hexdigest()

def get_category_and_descendant_ids(cat_id):
    ids = [cat_id]
    to_check = [cat_id]
    while to_check:
        child_ids = list(Category.objects.filter(parent_id__in=to_check).values_list("id", flat=True))
        if not child_ids:
            break
        ids.extend(child_ids)
        to_check = child_ids
    return ids

class ProductListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        start_time = time.time()
        category_param = request.query_params.get("categoryId") or request.query_params.get("category")
        category_id = None
        if category_param:
            try:
                category_id = int(category_param)
            except ValueError:
                return Response({"success": False, "message": "Invalid category id."}, status=status.HTTP_400_BAD_REQUEST)

        # Pagination parameters (Default 12 items for progressive loading)
        try:
            page = max(1, int(request.query_params.get("page", 1)))
        except (ValueError, TypeError):
            page = 1

        try:
            limit_param = request.query_params.get("limit")
            if limit_param is not None and limit_param.strip().lower() in ("all", "0"):
                limit = 100  # Safe upper cap
            elif limit_param is not None:
                limit = max(1, min(100, int(limit_param)))
            else:
                limit = 12
        except (ValueError, TypeError):
            limit = 12

        search_query = (request.query_params.get("search") or request.query_params.get("q") or "").strip()
        sort_query = (request.query_params.get("sort") or "id").strip().lower()

        # 1. Try Redis cache first
        query_key = normalize_listing_query(request.query_params)
        catalog_version = get_catalog_version()
        cache_key = KEYS.listing(catalog_version, query_key)
        settings_cache = get_cache_settings()

        cached = get_cache(cache_key)
        if cached is not None:
            if "products" not in cached and "data" in cached:
                cached["products"] = cached["data"]
            for prod in (cached.get("data") or cached.get("products") or []):
                if isinstance(prod, dict) and isinstance(prod.get("variants"), list):
                    for var in prod["variants"]:
                        if isinstance(var, dict) and not isinstance(var.get("attributes"), dict):
                            var["attributes"] = {}
            resp_time = (time.time() - start_time) * 1000
            record_cache_activity(
                event_type="HIT",
                endpoint="/api/products",
                response_time_ms=resp_time,
                status="cached",
                details=query_key
            )
            return Response(cached, status=status.HTTP_200_OK)

        # 2. Cache miss -> query DB
        qs = Product.objects.all()

        # Category filter (including child subcategories)
        if category_id is not None:
            target_cat_ids = get_category_and_descendant_ids(category_id)
            qs = qs.filter(category_id__in=target_cat_ids)

        # Search filter (name, brand, slug, tags)
        if search_query:
            qs = qs.filter(
                Q(name__icontains=search_query) |
                Q(brand__icontains=search_query) |
                Q(slug__icontains=search_query) |
                Q(category__name__icontains=search_query)
            )

        is_new_param = str(request.query_params.get("isNew") or "").strip().lower() in ("true", "1")
        on_sale_param = str(request.query_params.get("onSale") or "").strip().lower() in ("true", "1")
        if is_new_param:
            qs = qs.filter(is_new=True)
        if on_sale_param:
            qs = qs.filter(mrp__isnull=False, selling_price__lt=F("mrp"))

        # Active products only if status field exists
        qs = qs.filter(Q(status="active") | Q(status__isnull=True))

        # Sorting
        if sort_query in ("newest", "-created_at"):
            qs = qs.order_by("-created_at", "-id")
        elif sort_query in ("price_asc", "price_low", "price"):
            qs = qs.order_by("selling_price", "id")
        elif sort_query in ("price_desc", "price_high", "-price"):
            qs = qs.order_by("-selling_price", "-id")
        elif sort_query in ("popular", "rating"):
            qs = qs.order_by("-id")
        else:
            qs = qs.order_by("id")

        # Total count for pagination metadata
        total = qs.count()
        total_pages = math.ceil(total / limit) if limit else 1
        has_next_page = page < total_pages
        has_prev_page = page > 1

        # Database slice — only fetch requested batch!
        start_idx = (page - 1) * limit
        end_idx = start_idx + limit
        products = list(qs[start_idx:end_idx])
        product_ids = [p.id for p in products]

        # Ultra-fast batch fetch: Only fetch variants, inventory stock & delivery flags for the batch!
        variants_map = fetch_listing_variants_by_product_ids(product_ids) if product_ids else {}
        inv_map = {
            i.product_id: i
            for i in ProductInventory.objects.filter(product_id__in=product_ids)
        } if product_ids else {}
        delivery_map = fetch_delivery_flags_by_product_ids(product_ids) if product_ids else {}

        data_list = []
        for p in products:
            vars_list = variants_map.get(p.id)
            inv_row = inv_map.get(p.id)
            stock_qty = inv_row.stock_quantity if inv_row else 0
            low_thr = (
                inv_row.low_stock_threshold
                if inv_row and inv_row.low_stock_threshold is not None
                else 5
            )
            data_list.append(
                to_listing_api_product(
                    p,
                    vars_list,
                    stock_qty,
                    shipping_info=delivery_map.get(p.id),
                    low_stock_threshold=low_thr,
                )
            )

        pagination_meta = {
            "page": page,
            "limit": limit,
            "total": total,
            "totalPages": total_pages,
            "hasNextPage": has_next_page,
            "hasPrevPage": has_prev_page,
        }

        response_body = {
            "success": True,
            "data": data_list,
            "products": data_list,
            "pagination": pagination_meta,
        }

        # 3. Cache public listing
        ttl = settings_cache.get("productListings", 60)
        set_cache(cache_key, response_body, ttl=ttl)

        resp_time = (time.time() - start_time) * 1000
        record_cache_activity(
            event_type="MISS",
            endpoint="/api/products",
            response_time_ms=resp_time,
            status="db_success",
            details=f"{query_key} (page={page}, items={len(products)}/{total})"
        )

        return Response(response_body, status=status.HTTP_200_OK)

class ProductDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        start_time = time.time()
        identifier = str(pk).strip()
        is_numeric = identifier.isdigit()

        if is_numeric:
            product_id = int(identifier)
            cache_key = KEYS.productDetail(product_id)
        else:
            product_id = None
            product_slug = identifier
            cache_key = KEYS.productSlugDetail(product_slug)

        # 1. Try Redis cache
        cached = get_cache(cache_key)
        if cached is None and not is_numeric:
            cached = get_cache(f"product:slug:{product_slug}")
        if cached is not None:
            if "products" not in cached and "data" in cached:
                cached["products"] = cached["data"]
            for prod in (cached.get("data") or cached.get("products") or []):
                if isinstance(prod, dict) and isinstance(prod.get("variants"), list):
                    for var in prod["variants"]:
                        if isinstance(var, dict) and not isinstance(var.get("attributes"), dict):
                            var["attributes"] = {}
            resp_time = (time.time() - start_time) * 1000
            resolved_id = cached.get("data", {}).get("id") or product_id
            record_cache_activity(
                event_type="HIT",
                product_id=resolved_id,
                product_name=cached.get("data", {}).get("name"),
                endpoint=f"/api/products/{identifier}",
                response_time_ms=resp_time,
                status="cached"
            )
            return Response(cached, status=status.HTTP_200_OK)

        # 2. Fetch from DB
        if is_numeric:
            product = Product.objects.filter(id=product_id).first()
        else:
            product = Product.objects.filter(slug=product_slug).first()

        if not product:
            resp_time = (time.time() - start_time) * 1000
            record_cache_activity(
                event_type="MISS",
                product_id=product_id,
                endpoint=f"/api/products/{identifier}",
                response_time_ms=resp_time,
                status="db_not_found",
                details="Product not found"
            )
            return Response({"success": False, "message": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

        product_id = product.id
        variants_map = fetch_variants_by_product_ids([product.id])
        metadata_map = fetch_product_metadata_map([product.id])

        api_prod = to_api_product(
            product,
            variants_map.get(product.id),
            metadata_map.get(product.id)
        )

        response_body = {
            "success": True,
            "data": api_prod
        }

        settings_cache = get_cache_settings()
        ttl = settings_cache.get("productDetails", 86400)
        set_cache(KEYS.productDetail(product.id), response_body, ttl=ttl)
        if product.slug:
            set_cache(KEYS.productSlugDetail(product.slug), response_body, ttl=ttl)
            set_cache(f"product:slug:{product.slug}", response_body, ttl=ttl)

        resp_time = (time.time() - start_time) * 1000
        record_cache_activity(
            event_type="MISS",
            product_id=product.id,
            product_name=product.name,
            endpoint=f"/api/products/{identifier}",
            response_time_ms=resp_time,
            status="db_success"
        )

        return Response(response_body, status=status.HTTP_200_OK)
