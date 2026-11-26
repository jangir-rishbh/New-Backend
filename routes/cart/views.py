from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.authenticate import IsAuthenticatedCustom
from db.models import Cart, ProductVariant, VariantImage

def attach_cart_products(cart_items):
    variant_ids = [item.variant_id for item in cart_items if item.variant_id]
    variants = ProductVariant.objects.filter(id__in=variant_ids).select_related("product")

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

    # Variation sizes map & exact stock lookup by (variant_id, size_name.lower())
    sizes_by_variant = {}
    size_stock_map = {}
    if variant_ids:
        try:
            from db.models import VariantSize
            sizes = VariantSize.objects.filter(variant_id__in=variant_ids)
            for s in sizes:
                s_name = (s.size_name or "").strip()
                sizes_by_variant.setdefault(s.variant_id, []).append(s_name)
                size_stock_map[(s.variant_id, s_name.lower())] = int(s.stock if s.stock is not None else 0)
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

        # Exact stock for chosen size
        effective_stock = variant_stock
        if size:
            clean_size = str(size).strip().lower()
            key = (item.variant_id, clean_size)
            if key in size_stock_map:
                effective_stock = size_stock_map[key]

        # If color variant is completely out of stock, effective stock is 0
        if variant_stock <= 0:
            effective_stock = 0

        # Check product status
        prod_obj = v_data.get("products")
        if prod_obj and prod_obj.get("status") in ["draft", "archived", "inactive"]:
            effective_stock = 0

        is_out_of_stock = effective_stock <= 0

        v_data["color"] = color
        v_data["size"] = size
        v_data["selectedColor"] = color
        v_data["selectedSize"] = size
        v_data["stock"] = effective_stock
        v_data["is_out_of_stock"] = is_out_of_stock

        product_id = v_data.get("product_id") or (v_data.get("products") or {}).get("id")

        res.append({
            "id": item.id,
            "user_id": item.user_id,
            "product_id": product_id,
            "variant_id": item.variant_id,
            "quantity": item.quantity,
            "stock": effective_stock,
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
