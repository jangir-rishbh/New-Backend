import math
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import (
    Product, ProductVariant, VariantSize, VariantImage,
    ProductDescription, ProductInventory
)
from utils.product_helpers import (
    to_api_product,
    fetch_variants_by_product_ids,
    fetch_product_metadata_map,
)
from utils.slugify_utils import slugify
from config.product_cache import (
    invalidate_catalog_cache,
    invalidate_product_cache,
)

class AdminProductListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        page = max(1, int(request.query_params.get("page", 1)))
        limit = max(1, min(100, int(request.query_params.get("limit", 20))))
        category_id = request.query_params.get("categoryId")
        search = request.query_params.get("search")

        qs = Product.objects.all().order_by("-id")
        if category_id:
            qs = qs.filter(category_id=category_id)
        if search:
            qs = qs.filter(name__icontains=search)

        total = qs.count()
        start = (page - 1) * limit
        products = list(qs[start:start+limit])
        product_ids = [p.id for p in products]

        variants_map = fetch_variants_by_product_ids(product_ids) if product_ids else {}
        meta_map = fetch_product_metadata_map(product_ids) if product_ids else {}

        data_list = [to_api_product(p, variants_map.get(p.id), meta_map.get(p.id)) for p in products]

        return Response({
            "success": True,
            "data": data_list,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": math.ceil(total / limit) if limit else 1,
            }
        }, status=status.HTTP_200_OK)

    def post(self, request):
        body = request.data or {}
        name = body.get("name", "").strip()
        if not name:
            return Response({"success": False, "message": "Product name is required."}, status=status.HTTP_400_BAD_REQUEST)

        slug_val = body.get("slug") or slugify(name)
        product = Product.objects.create(
            name=name,
            description=body.get("description", ""),
            category_id=body.get("categoryId"),
            is_variable=bool(body.get("isVariable", False)),
            slug=slug_val,
            brand=body.get("brand"),
            status=body.get("status", "active"),
            mrp=body.get("mrp"),
            selling_price=body.get("sellingPrice") or body.get("price"),
            cost_price=body.get("costPrice"),
            pricing_mode=body.get("pricingMode", "same_price"),
            video_url=body.get("videoUrl"),
        )

        # Meta description
        ProductDescription.objects.create(
            product=product,
            short_description=body.get("shortDescription"),
            full_description=body.get("fullDescription") or body.get("description", ""),
            highlights=body.get("highlights", []),
            specifications=body.get("specifications", []),
            wash_care=body.get("washCare", []),
            package_contents=body.get("packageContents", []),
        )

        # Meta inventory
        ProductInventory.objects.create(
            product=product,
            sku=body.get("sku"),
            manage_stock=bool(body.get("manageStock", True)),
            stock_quantity=int(body.get("stockQuantity") or body.get("stock") or 0),
            low_stock_threshold=int(body.get("lowStockThreshold") or 5),
            stock_status="in_stock" if int(body.get("stockQuantity") or body.get("stock") or 0) > 0 else "out_of_stock",
        )

        # Variants
        variants_in = body.get("variants") or []
        for v in variants_in:
            pv = ProductVariant.objects.create(
                product=product,
                price=v.get("price", 0),
                mrp=v.get("mrp", 0),
                stock=v.get("stock", 0),
                sort_order=v.get("sortOrder", 0)
            )
            for img in v.get("images", []):
                VariantImage.objects.create(variant=pv, image_url=img)
            for sz in v.get("sizes", []):
                VariantSize.objects.create(variant=pv, size_name=sz.get("sizeName") or sz.get("name"), stock=sz.get("stock", 0))

        invalidate_catalog_cache()
        return Response({
            "success": True,
            "message": "Product created successfully.",
            "data": {"id": product.id, "name": product.name, "slug": product.slug}
        }, status=status.HTTP_201_CREATED)

class AdminProductDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request, pk):
        product = Product.objects.filter(id=pk).first()
        if not product:
            return Response({"success": False, "message": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

        variants_map = fetch_variants_by_product_ids([product.id])
        meta_map = fetch_product_metadata_map([product.id])
        data = to_api_product(product, variants_map.get(product.id), meta_map.get(product.id))
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def put(self, request, pk):
        product = Product.objects.filter(id=pk).first()
        if not product:
            return Response({"success": False, "message": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

        body = request.data or {}
        for field in ("name", "description", "slug", "brand", "status", "video_url", "pricing_mode"):
            if field in body:
                setattr(product, field, body[field])
        if "categoryId" in body: product.category_id = body["categoryId"]
        if "isVariable" in body: product.is_variable = bool(body["isVariable"])
        if "mrp" in body: product.mrp = body["mrp"]
        if "sellingPrice" in body: product.selling_price = body["sellingPrice"]
        if "costPrice" in body: product.cost_price = body["costPrice"]
        product.save()

        # Update metadata if present
        if "shortDescription" in body or "highlights" in body:
            d, _ = ProductDescription.objects.get_or_create(product=product)
            if "shortDescription" in body: d.short_description = body["shortDescription"]
            if "highlights" in body: d.highlights = body["highlights"]
            if "specifications" in body: d.specifications = body["specifications"]
            d.save()

        if "stockQuantity" in body or "sku" in body:
            inv, _ = ProductInventory.objects.get_or_create(product=product)
            if "sku" in body: inv.sku = body["sku"]
            if "stockQuantity" in body: inv.stock_quantity = int(body["stockQuantity"])
            inv.save()

        invalidate_product_cache(product.id)
        return Response({"success": True, "message": "Product updated successfully.", "data": {"id": product.id}}, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        product = Product.objects.filter(id=pk).first()
        if not product:
            return Response({"success": False, "message": "Product not found."}, status=status.HTTP_404_NOT_FOUND)
        pid = product.id
        product.delete()
        invalidate_product_cache(pid)
        return Response({"success": True, "message": "Product deleted successfully."}, status=status.HTTP_200_OK)

class AdminProductBulkDeleteView(APIView):
    permission_classes = [IsAdminUserStrict]

    def delete(self, request):
        ids = (request.data or {}).get("ids") or []
        if not ids:
            return Response({"success": False, "message": "IDs required for bulk delete."}, status=status.HTTP_400_BAD_REQUEST)
        Product.objects.filter(id__in=ids).delete()
        invalidate_catalog_cache()
        return Response({"success": True, "message": f"{len(ids)} products deleted."}, status=status.HTTP_200_OK)

class AdminProductSeedCatalogView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request):
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Catalog seeded."}, status=status.HTTP_200_OK)

class AdminVariantListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request, product_id):
        v_map = fetch_variants_by_product_ids([product_id])
        return Response({"success": True, "data": v_map.get(int(product_id), [])}, status=status.HTTP_200_OK)

    def post(self, request, product_id):
        body = request.data or {}
        v = ProductVariant.objects.create(
            product_id=product_id,
            price=body.get("price", 0),
            mrp=body.get("mrp", 0),
            stock=body.get("stock", 0),
            sort_order=body.get("sortOrder", 0)
        )
        for img in body.get("images", []):
            VariantImage.objects.create(variant=v, image_url=img)
        for sz in body.get("sizes", []):
            VariantSize.objects.create(variant=v, size_name=sz.get("sizeName") or sz.get("name"), stock=sz.get("stock", 0))

        invalidate_product_cache(int(product_id))
        return Response({"success": True, "message": "Variant created.", "data": {"id": v.id}}, status=status.HTTP_201_CREATED)

    def put(self, request, product_id):
        # Replace all variants
        ProductVariant.objects.filter(product_id=product_id).delete()
        variants_in = request.data if isinstance(request.data, list) else (request.data.get("variants") or [])
        created = []
        for v in variants_in:
            pv = ProductVariant.objects.create(
                product_id=product_id,
                price=v.get("price", 0),
                mrp=v.get("mrp", 0),
                stock=v.get("stock", 0),
                sort_order=v.get("sortOrder", 0)
            )
            for img in v.get("images", []):
                VariantImage.objects.create(variant=pv, image_url=img)
            for sz in v.get("sizes", []):
                VariantSize.objects.create(variant=pv, size_name=sz.get("sizeName") or sz.get("name"), stock=sz.get("stock", 0))
            created.append(pv.id)

        invalidate_product_cache(int(product_id))
        return Response({"success": True, "message": "Variants replaced successfully.", "data": created}, status=status.HTTP_200_OK)

class AdminVariantDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def put(self, request, product_id, variant_id):
        v = ProductVariant.objects.filter(id=variant_id, product_id=product_id).first()
        if not v:
            return Response({"success": False, "message": "Variant not found."}, status=status.HTTP_404_NOT_FOUND)
        body = request.data or {}
        if "price" in body: v.price = body["price"]
        if "mrp" in body: v.mrp = body["mrp"]
        if "stock" in body: v.stock = body["stock"]
        if "sortOrder" in body: v.sort_order = body["sortOrder"]
        v.save()

        if "images" in body:
            VariantImage.objects.filter(variant=v).delete()
            for img in body["images"]:
                VariantImage.objects.create(variant=v, image_url=img)

        invalidate_product_cache(int(product_id))
        return Response({"success": True, "message": "Variant updated."}, status=status.HTTP_200_OK)

    def delete(self, request, product_id, variant_id):
        v = ProductVariant.objects.filter(id=variant_id, product_id=product_id).first()
        if not v:
            return Response({"success": False, "message": "Variant not found."}, status=status.HTTP_404_NOT_FOUND)
        v.delete()
        invalidate_product_cache(int(product_id))
        return Response({"success": True, "message": "Variant deleted."}, status=status.HTTP_200_OK)

