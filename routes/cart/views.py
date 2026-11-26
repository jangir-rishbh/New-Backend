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

        variant_map[v.id] = {
            "id": v.id,
            "product_id": v.product_id,
            "price": v_price,
            "mrp": float(v.mrp or 0),
            "stock": v.stock,
            "image": imgs[0] if imgs else None,
            "images": imgs,
            "products": norm_prod,
        }

    res = []
    for item in cart_items:
        v_data = variant_map.get(item.variant_id)
        res.append({
            "id": item.id,
            "user_id": item.user_id,
            "variant_id": item.variant_id,
            "quantity": item.quantity,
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

        effective_uid = request.user.id if not getattr(request.user, "is_admin_flag", False) else (user_id or request.user.id)

        if not effective_uid or not variant_id:
            return Response({"success": False, "message": "User ID and Variant ID are required."}, status=status.HTTP_400_BAD_REQUEST)

        existing = Cart.objects.filter(user_id=effective_uid, variant_id=variant_id).first()
        if existing:
            existing.quantity += quantity
            existing.save()
            data = {"id": existing.id, "user_id": existing.user_id, "variant_id": existing.variant_id, "quantity": existing.quantity}
            return Response({"success": True, "data": data}, status=status.HTTP_200_OK)
        else:
            new_item = Cart.objects.create(user_id=effective_uid, variant_id=variant_id, quantity=quantity)
            data = {"id": new_item.id, "user_id": new_item.user_id, "variant_id": new_item.variant_id, "quantity": new_item.quantity}
            return Response({"success": True, "data": data}, status=status.HTTP_201_CREATED)

    def put(self, request, user_id=None, pk=None):
        item_id = pk or user_id
        item = Cart.objects.filter(id=item_id).first()
        if not item:
            return Response({"success": False, "message": "Cart item not found."}, status=status.HTTP_404_NOT_FOUND)

        if str(item.user_id) != str(request.user.id) and not getattr(request.user, "is_admin_flag", False):
            return Response({"success": False, "message": "Forbidden: Cannot modify another user's cart item."}, status=status.HTTP_403_FORBIDDEN)

        quantity = int(request.data.get("quantity", 1))
        if quantity < 1:
            item.delete()
            return Response({"success": True, "message": "Item removed from cart."}, status=status.HTTP_200_OK)

        item.quantity = quantity
        item.save()
        return Response({
            "success": True,
            "data": {"id": item.id, "user_id": item.user_id, "variant_id": item.variant_id, "quantity": item.quantity}
        }, status=status.HTTP_200_OK)

    def delete(self, request, user_id=None, pk=None):
        item_id = pk or user_id
        item = Cart.objects.filter(id=item_id).first()
        if not item:
            return Response({"success": False, "message": "Cart item not found."}, status=status.HTTP_404_NOT_FOUND)

        if str(item.user_id) != str(request.user.id) and not getattr(request.user, "is_admin_flag", False):
            return Response({"success": False, "message": "Forbidden: Cannot delete another user's cart item."}, status=status.HTTP_403_FORBIDDEN)

        item.delete()
        return Response({"success": True, "message": "Item removed from cart successfully."}, status=status.HTTP_200_OK)

class CartItemDetailView(CartListView):
    pass

