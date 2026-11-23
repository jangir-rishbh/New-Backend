import json
import logging
from django.db import models
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import (
    Product,
    ProductVariant,
    VariantSize,
    ProductInventory,
    VariantValuePivot,
    ProductDescription,
)
from config.product_cache import invalidate_catalog_cache, invalidate_product_cache

logger = logging.getLogger(__name__)


def build_inventory_items():
    """
    Constructs a flattened list of all inventory items across products, variants, and sizes.
    """
    # 1. Fetch inventories map
    inventories = {inv.product_id: inv for inv in ProductInventory.objects.all()}

    # 2. Fetch size pricing specs from ProductDescription
    size_pricing_map = {}
    descriptions = ProductDescription.objects.all()
    for desc in descriptions:
        raw_specs = desc.specifications or []
        for sp in raw_specs:
            if isinstance(sp, dict):
                k = sp.get("key")
                v_str = sp.get("value")
                if k in ("_variant_size_pricing", "_size_pricing") and v_str:
                    try:
                        parsed = json.loads(v_str) if isinstance(v_str, str) else v_str
                        if isinstance(parsed, dict):
                            size_pricing_map.setdefault(desc.product_id, {})[k] = parsed
                    except Exception:
                        pass

    # 3. Fetch variants
    variants = list(
        ProductVariant.objects.select_related("product")
        .order_by("-product__id", "sort_order", "id")
    )
    if not variants:
        return []

    var_ids = [v.id for v in variants]

    # 4. Fetch sizes grouped by variant
    sizes_by_var = {}
    for s in VariantSize.objects.filter(variant_id__in=var_ids).order_by("id"):
        sizes_by_var.setdefault(s.variant_id, []).append(s)

    # 5. Fetch attributes (e.g. Colour) grouped by variant
    attrs_by_var = {}
    try:
        pivots = VariantValuePivot.objects.filter(variant_id__in=var_ids).select_related(
            "variable_value__variable"
        )
        for piv in pivots:
            if piv.variable_value and piv.variable_value.variable:
                attr_name = piv.variable_value.variable.name
                attr_label = piv.variable_value.label
                if attr_name and attr_label:
                    attrs_by_var.setdefault(piv.variant_id, {})[attr_name] = attr_label
    except Exception as e:
        logger.warning(f"Error reading variant attributes: {e}")

    items = []

    for v in variants:
        prod = v.product
        if not prod:
            continue

        inv = inventories.get(prod.id)
        threshold = inv.low_stock_threshold if inv and inv.low_stock_threshold is not None else 5
        prod_sku = inv.sku if inv and inv.sku else ""
        prod_active = (prod.status or "").lower() == "active"

        # Attributes display (e.g. "Space Grey" or "Black")
        attrs = attrs_by_var.get(v.id, {})
        attr_str = " / ".join([str(val) for val in attrs.values()]) if attrs else ""

        # Price specs for this product
        prod_pricing = size_pricing_map.get(prod.id, {})
        var_sz_pricing = prod_pricing.get("_variant_size_pricing") or {}
        general_sz_pricing = prod_pricing.get("_size_pricing") or {}

        v_sizes = sizes_by_var.get(v.id, [])

        if v_sizes:
            # Variant has multiple sizes -> each size is an inventory row
            for s in v_sizes:
                size_label = str(s.size_name).strip() if s.size_name else ""
                
                # Determine display name
                if attr_str and size_label:
                    variant_display = f"{attr_str} — {size_label}"
                elif size_label:
                    variant_display = size_label
                elif attr_str:
                    variant_display = attr_str
                else:
                    variant_display = "Standard"

                # Size specific price directly from variant_sizes or fallback to variant
                s_price = float(s.price) if s.price is not None else float(v.price or 0.0)
                if s.mrp is not None:
                    s_mrp = float(s.mrp)
                else:
                    s_mrp = float(v.mrp or 0.0)

                row_sku = s.sku or v.sku or (f"{prod_sku}-{s.id}" if prod_sku else f"SKU-{prod.id}-{v.id}-{s.id}")
                stock_val = s.stock if s.stock is not None else 0

                items.append({
                    "id": f"sz_{s.id}",
                    "rowKey": f"sz_{s.id}",
                    "sizeId": s.id,
                    "variantId": v.id,
                    "productId": prod.id,
                    "productName": prod.name,
                    "productStatus": prod.status or "active",
                    "sku": row_sku,
                    "variantName": variant_display,
                    "sizeName": size_label,
                    "attributeSummary": attr_str,
                    "stock": stock_val,
                    "threshold": threshold,
                    "price": s_price,
                    "active": prod_active,
                    "isLowStock": stock_val <= threshold,
                    "isOutOfStock": stock_val <= 0,
                })
        else:
            # Variant has no size breakdown -> variant itself is an inventory row
            variant_display = attr_str if attr_str else "Standard"
            row_sku = v.sku or (f"{prod_sku}-{v.id}" if prod_sku else f"SKU-{prod.id}-{v.id}")
            stock_val = v.stock if v.stock is not None else 0
            v_price = float(v.price or 0.0)

            items.append({
                "id": f"var_{v.id}",
                "rowKey": f"var_{v.id}",
                "sizeId": None,
                "variantId": v.id,
                "productId": prod.id,
                "productName": prod.name,
                "productStatus": prod.status or "active",
                "sku": row_sku,
                "variantName": variant_display,
                "sizeName": None,
                "attributeSummary": attr_str,
                "stock": stock_val,
                "threshold": threshold,
                "price": v_price,
                "active": prod_active,
                "isLowStock": stock_val <= threshold,
                "isOutOfStock": stock_val <= 0,
            })

    return items


class AdminInventoryListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        search_query = (request.query_params.get("search") or "").strip().lower()
        low_stock_only = request.query_params.get("lowStockOnly") in ("true", "1", "True")
        
        try:
            page = max(1, int(request.query_params.get("page", 1)))
        except (ValueError, TypeError):
            page = 1
            
        try:
            limit = min(500, max(1, int(request.query_params.get("limit", 100))))
        except (ValueError, TypeError):
            limit = 100

        items = build_inventory_items()

        # Apply search filter
        if search_query:
            items = [
                it for it in items
                if (
                    search_query in it["productName"].lower()
                    or search_query in it["sku"].lower()
                    or search_query in it["variantName"].lower()
                )
            ]

        # Apply low-stock filter
        if low_stock_only:
            items = [it for it in items if it["isLowStock"]]

        total_items = len(items)
        start_idx = (page - 1) * limit
        end_idx = start_idx + limit
        paginated_items = items[start_idx:end_idx]

        return Response({
            "success": True,
            "message": "Inventory fetched successfully",
            "data": {
                "items": paginated_items,
                "total": total_items,
                "page": page,
                "limit": limit,
                "totalPages": (total_items + limit - 1) // limit if limit > 0 else 1,
            }
        }, status=status.HTTP_200_OK)


class AdminInventoryUpdateView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request):
        data = request.data or {}
        size_id = data.get("sizeId")
        variant_id = data.get("variantId")
        product_id = data.get("productId")
        raw_stock = data.get("stock")
        raw_threshold = data.get("threshold")

        if raw_stock is None:
            return Response({
                "success": False,
                "message": "Stock value is required."
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            new_stock = max(0, int(raw_stock))
        except (ValueError, TypeError):
            return Response({
                "success": False,
                "message": "Invalid stock value; must be an integer."
            }, status=status.HTTP_400_BAD_REQUEST)

        new_threshold = None
        if raw_threshold is not None:
            try:
                new_threshold = max(0, int(raw_threshold))
            except (ValueError, TypeError):
                pass

        resolved_product_id = product_id

        # 1. Update size if size_id provided
        if size_id:
            try:
                size_obj = VariantSize.objects.filter(id=int(size_id)).select_related("variant").first()
                if not size_obj:
                    return Response({
                        "success": False,
                        "message": f"Variant size #{size_id} not found."
                    }, status=status.HTTP_404_NOT_FOUND)

                size_obj.stock = new_stock
                size_obj.save(update_fields=["stock"])

                v_id = size_obj.variant_id
                resolved_product_id = size_obj.variant.product_id if size_obj.variant else resolved_product_id

                # Recalculate variant stock
                total_var_stock = (
                    VariantSize.objects.filter(variant_id=v_id).aggregate(models.Sum("stock"))["stock__sum"]
                    or 0
                )
                ProductVariant.objects.filter(id=v_id).update(stock=total_var_stock)

            except Exception as e:
                logger.error(f"Failed to update size stock: {e}")
                return Response({
                    "success": False,
                    "message": f"Error updating size stock: {str(e)}"
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        elif variant_id:
            # Update variant directly
            try:
                v_obj = ProductVariant.objects.filter(id=int(variant_id)).first()
                if not v_obj:
                    return Response({
                        "success": False,
                        "message": f"Product variant #{variant_id} not found."
                    }, status=status.HTTP_404_NOT_FOUND)

                v_obj.stock = new_stock
                v_obj.save(update_fields=["stock"])
                resolved_product_id = v_obj.product_id

                # If single standard size exists, sync it too
                first_size = VariantSize.objects.filter(variant_id=v_obj.id).first()
                if first_size:
                    first_size.stock = new_stock
                    first_size.save(update_fields=["stock"])

            except Exception as e:
                logger.error(f"Failed to update variant stock: {e}")
                return Response({
                    "success": False,
                    "message": f"Error updating variant stock: {str(e)}"
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        else:
            return Response({
                "success": False,
                "message": "Either sizeId or variantId must be provided."
            }, status=status.HTTP_400_BAD_REQUEST)

        # 2. Recalculate overall product inventory stock
        if resolved_product_id:
            try:
                total_prod_stock = (
                    ProductVariant.objects.filter(product_id=resolved_product_id).aggregate(
                        models.Sum("stock")
                    )["stock__sum"]
                    or 0
                )
                inv = ProductInventory.objects.filter(product_id=resolved_product_id).first()
                if inv:
                    inv.stock_quantity = total_prod_stock
                    if new_threshold is not None:
                        inv.low_stock_threshold = new_threshold
                    inv.save()
                elif new_threshold is not None:
                    ProductInventory.objects.create(
                        product_id=resolved_product_id,
                        stock_quantity=total_prod_stock,
                        low_stock_threshold=new_threshold
                    )
            except Exception as e:
                logger.warning(f"Failed to sync ProductInventory for product {resolved_product_id}: {e}")

        # 3. Invalidate caches
        if resolved_product_id:
            try:
                invalidate_product_cache(resolved_product_id)
            except Exception:
                pass
        try:
            invalidate_catalog_cache()
        except Exception:
            pass

        # Determine threshold for response
        threshold_for_item = 5
        if resolved_product_id:
            inv = ProductInventory.objects.filter(product_id=resolved_product_id).first()
            if inv and inv.low_stock_threshold is not None:
                threshold_for_item = inv.low_stock_threshold

        return Response({
            "success": True,
            "message": "Stock updated successfully.",
            "data": {
                "sizeId": size_id,
                "variantId": variant_id,
                "productId": resolved_product_id,
                "stock": new_stock,
                "threshold": threshold_for_item,
                "isLowStock": new_stock <= threshold_for_item,
                "isOutOfStock": new_stock <= 0,
            }
        }, status=status.HTTP_200_OK)
