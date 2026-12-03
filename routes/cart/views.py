from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.authenticate import IsAuthenticatedCustom
from db.models import (
    Cart,
    ProductVariant,
    VariantImage,
    ProductInventory,
    ProductDescription,
)
from utils.product_helpers import fetch_delivery_flags_by_product_ids

def attach_cart_products(cart_items):
    variant_ids = [item.variant_id for item in cart_items if item.variant_id]
    variants = list(ProductVariant.objects.filter(id__in=variant_ids).select_related("product"))
    prod_ids = [v.product_id for v in variants if v.product_id]
    delivery_map = fetch_delivery_flags_by_product_ids(prod_ids)
    low_thresh_map = {
        inv["product_id"]: int(inv.get("low_stock_threshold") if inv.get("low_stock_threshold") is not None else 5)
        for inv in ProductInventory.objects.filter(product_id__in=prod_ids).values("product_id", "low_stock_threshold")
    } if prod_ids else {}
    size_spec_pricing_map = {}
    if prod_ids:
        import json
        for d in ProductDescription.objects.filter(product_id__in=prod_ids).values("product_id", "specifications"):
            raw_specs = d.get("specifications")
            if isinstance(raw_specs, str):
                try:
                    raw_specs = json.loads(raw_specs)
                except Exception:
                    raw_specs = None
            if isinstance(raw_specs, list):
                sp_bundle = {}
                for sp in raw_specs:
                    if isinstance(sp, dict) and sp.get("key") in ("_size_pricing", "_variant_size_pricing"):
                        val = sp.get("value")
                        try:
                            parsed = json.loads(val) if isinstance(val, str) else val
                            if isinstance(parsed, dict):
                                sp_bundle[sp["key"]] = parsed
                        except Exception:
                            pass
                if sp_bundle:
                    size_spec_pricing_map[d["product_id"]] = sp_bundle

    # Images map
    images_qs = VariantImage.objects.filter(variant_id__in=variant_ids).order_by("sort_order")
    images_by_variant = {}
    for img in images_qs:
        images_by_variant.setdefault(img.variant_id, []).append(img.image_url)

    # Variation attributes map (Colour, Color, etc.)
    attrs_by_variant = {}
    if variant_ids:
        try:
            from db.models import VariantValuePivot
            pivots = VariantValuePivot.objects.filter(variant_id__in=variant_ids).select_related("variable_value__variable")
            for p in pivots:
                if p.variable_value and p.variable_value.variable:
                    var_name = p.variable_value.variable.name
                    val_label = p.variable_value.label
                    if var_name and val_label:
                        attrs_by_variant.setdefault(p.variant_id, {})[var_name] = val_label
        except Exception:
            pass

    # Variation sizes map & exact stock/price lookup by (variant_id, size_name.lower())
    sizes_by_variant = {}
    size_stock_map = {}
    size_price_map = {}
    if variant_ids:
        try:
            from db.models import VariantSize
            sizes = VariantSize.objects.filter(variant_id__in=variant_ids)
            for s in sizes:
                s_name = (s.size_name or "").strip()
                sizes_by_variant.setdefault(s.variant_id, []).append(s_name)
                key = (s.variant_id, s_name.lower())
                size_stock_map[key] = int(s.stock if s.stock is not None else 0)
                size_price_map[key] = (
                    float(s.price) if s.price is not None and float(s.price) > 0 else None,
                    float(s.mrp) if s.mrp is not None and float(s.mrp) > 0 else None,
                )
        except Exception:
            pass

    variant_map = {}
    for v in variants:
        imgs = images_by_variant.get(v.id, [])
        prod = v.product
        prod_mrp = float(prod.mrp) if (prod and prod.mrp) else (float(v.mrp) if v.mrp else None)
        v_price = float(v.price)
        norm_prod = None
        if prod:
            desc = getattr(prod, "description", None)
            if desc is None and hasattr(prod, "description_meta"):
                try:
                    desc = prod.description_meta.short_description or prod.description_meta.full_description
                except Exception:
                    desc = None

            ship_info = delivery_map.get(prod.id, {})
            ship_class = ship_info.get("shippingClass") or "Standard"
            is_free_ship = bool(ship_info.get("isFreeDelivery")) or ship_class.strip().lower() == "free shipping"
            low_thresh = low_thresh_map.get(prod.id, 5)

            norm_prod = {
                "id": prod.id,
                "name": prod.name,
                "description": desc,
                "category_id": prod.category_id,
                "mrp": prod_mrp,
                "price": v_price,
                "sellingPrice": float(prod.selling_price) if prod.selling_price else v_price,
                "image": imgs[0] if imgs else None,
                "status": prod.status,
                "lowStockThreshold": low_thresh,
                "inventory": {
                    "lowStockThreshold": low_thresh,
                },
                "isFreeDelivery": is_free_ship,
                "shippingClass": ship_class,
                "shipping": {
                    "shippingClass": ship_class,
                    "isFreeDelivery": is_free_ship,
                },
            }

        v_attrs = attrs_by_variant.get(v.id, {})
        v_color = v_attrs.get("Colour") or v_attrs.get("Color") or v_attrs.get("colour")
        v_sizes = sizes_by_variant.get(v.id, [])
        default_size = v_sizes[0] if len(v_sizes) == 1 else None

        variant_map[v.id] = {
            "id": v.id,
            "product_id": v.product_id,
            "price": v_price,
            "mrp": float(v.mrp or 0),
            "stock": v.stock,
            "image": imgs[0] if imgs else None,
            "images": imgs,
            "color": v_color,
            "size": default_size,
            "selectedColor": v_color,
            "selectedSize": default_size,
            "attributes": v_attrs,
            "products": norm_prod,
        }

    res = []
    for item in cart_items:
        v_data = dict(variant_map.get(item.variant_id) or {})
        v_sizes = sizes_by_variant.get(item.variant_id, [])

        prod_data = getattr(item, "product_data", None)
        if not isinstance(prod_data, dict):
            prod_data = {}

        # Color resolution: item.color -> v_data.color -> prod_data
        color = getattr(item, "color", None) or v_data.get("color") or prod_data.get("selectedColor") or prod_data.get("color")

        # Size resolution: item.size -> prod_data -> v_data.size -> default if only 1 size
        size = getattr(item, "size", None) or prod_data.get("selectedSize") or prod_data.get("size") or v_data.get("size")
        if not size and v_sizes and len(v_sizes) == 1:
            size = v_sizes[0]

        # Color variant stock
        variant_stock = int(v_data.get("stock") if v_data.get("stock") is not None else 0)

        # Exact stock and size-specific price/MRP for chosen size
        effective_stock = variant_stock
        product_id = v_data.get("product_id") or (v_data.get("products") or {}).get("id")
        resolved_price = v_data.get("price")
        resolved_mrp = v_data.get("mrp")
        if size:
            clean_size = str(size).strip().lower()
            key = (item.variant_id, clean_size)
            if key in size_stock_map:
                effective_stock = size_stock_map[key]
            sz_p, sz_m = size_price_map.get(key, (None, None))
            if sz_p is not None:
                resolved_price = sz_p
            if sz_m is not None:
                resolved_mrp = sz_m
            if sz_p is None and product_id in size_spec_pricing_map:
                sp_bundle = size_spec_pricing_map[product_id]
                gen_sp = sp_bundle.get("_size_pricing") or {}
                for sk, sv in gen_sp.items():
                    if str(sk).strip().lower() == clean_size and isinstance(sv, dict):
                        try:
                            if sv.get("price"):
                                resolved_price = float(sv["price"])
                            if sv.get("mrp"):
                                resolved_mrp = float(sv["mrp"])
                        except (TypeError, ValueError):
                            pass
                        break

        # If color variant is completely out of stock, effective stock is 0
        if variant_stock <= 0:
            effective_stock = 0

        # Check product status
        prod_obj = v_data.get("products")
        if prod_obj and prod_obj.get("status") in ["draft", "archived", "inactive"]:
            effective_stock = 0

        is_out_of_stock = effective_stock <= 0
        low_thresh = low_thresh_map.get(product_id, 5)

        v_data["color"] = color
        v_data["size"] = size
        v_data["selectedColor"] = color
        v_data["selectedSize"] = size
        v_data["stock"] = effective_stock
        v_data["price"] = resolved_price
        v_data["mrp"] = resolved_mrp
        v_data["lowStockThreshold"] = low_thresh
        v_data["is_out_of_stock"] = is_out_of_stock

        res.append({
            "id": item.id,
            "user_id": item.user_id,
            "product_id": product_id,
            "variant_id": item.variant_id,
            "quantity": item.quantity,
            "stock": effective_stock,
            "lowStockThreshold": low_thresh,
            "is_out_of_stock": is_out_of_stock,
            "color": color,
            "size": size,
            "selected_color": color,
            "selected_size": size,
            "selectedColor": color,
            "selectedSize": size,
            "created_at": item.created_at.isoformat() if hasattr(item.created_at, "isoformat") else str(item.created_at),
            "variant": v_data,
            "product": v_data.get("products") if v_data else None,
        })
    return res

class CartListView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def get(self, request, user_id=None, pk=None):
        requested_uid = user_id or pk
        if not requested_uid:
            requested_uid = request.user.id

        if str(requested_uid) != str(request.user.id) and not getattr(request.user, "is_admin_flag", False):
            return Response({"success": False, "message": "Forbidden: Cannot access another user's cart."}, status=status.HTTP_403_FORBIDDEN)

        cart_items = Cart.objects.filter(user_id=requested_uid).order_by("id")
        data = attach_cart_products(cart_items)
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def post(self, request):
        body = request.data or {}
        user_id = body.get("userId")
        variant_id = body.get("variantId")
        quantity = int(body.get("quantity", 1))
        product = body.get("product") or {}

        effective_uid = request.user.id if not getattr(request.user, "is_admin_flag", False) else (user_id or request.user.id)

        if not effective_uid or not variant_id:
            return Response({"success": False, "message": "User ID and Variant ID are required."}, status=status.HTTP_400_BAD_REQUEST)

        size = body.get("size") or body.get("selectedSize") or product.get("selectedSize") or product.get("size") or None
        color = body.get("color") or body.get("selectedColor") or product.get("selectedColor") or product.get("color") or None

        if size:
            size = str(size).strip()
        if color:
            color = str(color).strip()

        # Fallback to variant's color from VariantValuePivot if not provided
        if not color:
            try:
                from db.models import VariantValuePivot
                pivot = VariantValuePivot.objects.filter(variant_id=variant_id).select_related("variable_value__variable").first()
                if pivot and pivot.variable_value:
                    color = pivot.variable_value.label
            except Exception:
                pass

        # Existing check matching user + variant AND exact size AND exact color
        qs = Cart.objects.filter(user_id=effective_uid, variant_id=variant_id)
        if size:
            qs = qs.filter(size__iexact=size)
        else:
            from django.db.models import Q
            qs = qs.filter(Q(size__isnull=True) | Q(size=""))

        if color:
            qs = qs.filter(color__iexact=color)
        else:
            from django.db.models import Q
            qs = qs.filter(Q(color__isnull=True) | Q(color=""))

        existing_item = qs.first()

        if existing_item:
            existing_item.quantity += quantity
            if size and not existing_item.size:
                existing_item.size = size
            if color and not existing_item.color:
                existing_item.color = color
            existing_item.save()
            data = attach_cart_products([existing_item])[0]
            return Response({"success": True, "data": data}, status=status.HTTP_200_OK)
        else:
            new_item = Cart.objects.create(
                user_id=effective_uid,
                variant_id=variant_id,
                quantity=quantity,
                size=size,
                color=color,
                product_data=product if isinstance(product, dict) else None
            )
            data = attach_cart_products([new_item])[0]
            return Response({"success": True, "data": data}, status=status.HTTP_201_CREATED)

    def put(self, request, user_id=None, pk=None):
        item_id = pk or user_id
        effective_uid = request.user.id
        is_admin = getattr(request.user, "is_admin_flag", False)

        item = Cart.objects.filter(id=item_id).first()
        if not item and effective_uid:
            item = Cart.objects.filter(user_id=effective_uid, variant_id=item_id).first()

        if not item:
            return Response({"success": False, "message": "Cart item not found."}, status=status.HTTP_404_NOT_FOUND)

        if str(item.user_id) != str(request.user.id) and not is_admin:
            return Response({"success": False, "message": "Forbidden: Cannot modify another user's cart item."}, status=status.HTTP_403_FORBIDDEN)

        quantity = int(request.data.get("quantity", 1))
        if quantity < 1:
            item.delete()
            return Response({"success": True, "message": "Item removed from cart."}, status=status.HTTP_200_OK)

        item.quantity = quantity
        item.save()
        return Response({
            "success": True,
            "data": {
                "id": item.id,
                "user_id": item.user_id,
                "variant_id": item.variant_id,
                "quantity": item.quantity,
                "size": item.size,
                "color": item.color,
            }
        }, status=status.HTTP_200_OK)

    def delete(self, request, user_id=None, pk=None):
        item_id = pk or user_id
        effective_uid = request.user.id
        is_admin = getattr(request.user, "is_admin_flag", False)

        item = Cart.objects.filter(id=item_id).first()
        if not item and effective_uid:
            item = Cart.objects.filter(user_id=effective_uid, variant_id=item_id).first()

        if not item:
            # Idempotent delete: If already deleted or not found, it is successfully removed
            return Response({"success": True, "message": "Item removed from cart successfully."}, status=status.HTTP_200_OK)

        if str(item.user_id) != str(request.user.id) and not is_admin:
            return Response({"success": False, "message": "Forbidden: Cannot delete another user's cart item."}, status=status.HTTP_403_FORBIDDEN)

        item.delete()
        return Response({"success": True, "message": "Item removed from cart successfully."}, status=status.HTTP_200_OK)

class CartItemDetailView(CartListView):
    pass
