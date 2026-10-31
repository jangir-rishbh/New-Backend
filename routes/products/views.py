import time
import hashlib
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny

from db.models import Product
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
    fetch_variants_by_product_ids,
    fetch_product_metadata_map,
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
        qs = Product.objects.all().order_by("id")
        if category_id is not None:
            qs = qs.filter(category_id=category_id)

        products = list(qs)
        product_ids = [p.id for p in products]

        variants_map = fetch_variants_by_product_ids(product_ids) if product_ids else {}
        metadata_map = fetch_product_metadata_map(product_ids) if product_ids else {}

        data_list = []
        for p in products:
            vars_list = variants_map.get(p.id)
            meta = metadata_map.get(p.id)
            data_list.append(to_api_product(p, vars_list, meta))

        response_body = {
            "success": True,
            "data": data_list,
            "products": data_list,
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
            details=f"{query_key} ({len(products)} items)"
        )

        return Response(response_body, status=status.HTTP_200_OK)

class ProductDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        start_time = time.time()
        try:
            product_id = int(pk)
        except ValueError:
            return Response({"success": False, "message": "Invalid product id."}, status=status.HTTP_400_BAD_REQUEST)

        cache_key = KEYS.productDetail(product_id)

        # 1. Try Redis cache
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
                product_id=product_id,
                product_name=cached.get("data", {}).get("name"),
                endpoint=f"/api/products/{product_id}",
                response_time_ms=resp_time,
                status="cached"
            )
            return Response(cached, status=status.HTTP_200_OK)

        # 2. Fetch from DB
        product = Product.objects.filter(id=product_id).first()
        if not product:
            resp_time = (time.time() - start_time) * 1000
            record_cache_activity(
                event_type="MISS",
                product_id=product_id,
                endpoint=f"/api/products/{product_id}",
                response_time_ms=resp_time,
                status="db_not_found",
                details="Product not found"
            )
            return Response({"success": False, "message": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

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
        ttl = settings_cache.get("productDetails", 60)
        set_cache(cache_key, response_body, ttl=ttl)

        resp_time = (time.time() - start_time) * 1000
        record_cache_activity(
            event_type="MISS",
            product_id=product_id,
            product_name=product.name,
            endpoint=f"/api/products/{product_id}",
            response_time_ms=resp_time,
            status="db_success"
        )

        return Response(response_body, status=status.HTTP_200_OK)
