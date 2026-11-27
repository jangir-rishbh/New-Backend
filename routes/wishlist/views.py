from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.authenticate import IsAuthenticatedCustom
from db.models import Wishlist, Product, ProductVariant, VariantImage, VariantValuePivot

def attach_wishlist_products(items):
    prod_ids = [item.product_id for item in items if item.product_id]
    products = {p.id: p for p in Product.objects.filter(id__in=prod_ids)} if prod_ids else {}

    # Batch query all variants for these products
    v_by_prod = {}
    v_by_id = {}
    v_ids = []
    if prod_ids:
        try:
            all_variants = list(ProductVariant.objects.filter(product_id__in=prod_ids).order_by("sort_order", "id"))
            for v in all_variants:
                v_by_prod.setdefault(v.product_id, []).append(v)
                v_by_id[v.id] = v
                v_ids.append(v.id)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning("Failed to fetch wishlist product variants: %s", e)

    # Batch query images for these variants
    img_by_v = {}
    if v_ids:
        try:
            images = VariantImage.objects.filter(variant_id__in=v_ids).order_by("sort_order", "id")
            for img in images:
                url = (img.image_url or "").strip()
                if url and "example.com" not in url and (url.startswith("http://") or url.startswith("https://")):
                    img_by_v.setdefault(img.variant_id, []).append(url)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning("Failed to fetch wishlist variant images: %s", e)

    # Batch query colour attribute labels for these variants
    color_by_v = {}
    if v_ids:
        try:
            pivots = VariantValuePivot.objects.filter(variant_id__in=v_ids).select_related("variable_value__variable")
            for p in pivots:
                if p.variable_value and p.variable_value.variable:
                    v_name = (p.variable_value.variable.name or "").lower()
                    if "col" in v_name:
                        color_by_v[p.variant_id] = p.variable_value.label
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning("Failed to fetch wishlist variant colours: %s", e)

    res = []
    for item in items:
        p = products.get(item.product_id)
        p_data = None
        item_color = item.color or ""
        item_variant_id = item.variant_id or None

        # Resolve variant and color if missing
        p_vars = v_by_prod.get(item.product_id, [])
        matched_var = None
        if item_variant_id and item_variant_id in v_by_id:
            matched_var = v_by_id[item_variant_id]
            if not item_color and item_variant_id in color_by_v:
                item_color = color_by_v[item_variant_id]
        elif item_color:
            for v in p_vars:
                if color_by_v.get(v.id, "").lower() == str(item_color).strip().lower():
                    matched_var = v
                    item_variant_id = v.id
                    break

        if not item_color and isinstance(item.product_data, dict):
            item_color = item.product_data.get("color") or item.product_data.get("selectedColor") or ""

        if not item_color and p_vars:
            first_v = p_vars[0]
            item_color = color_by_v.get(first_v.id, "")
            if not matched_var:
                matched_var = first_v
                item_variant_id = first_v.id

        # Resolve variant-specific image
        var_img = None
        if matched_var and matched_var.id in img_by_v and img_by_v[matched_var.id]:
            var_img = img_by_v[matched_var.id][0]
        elif p_vars:
            for v in p_vars:
                if v.id in img_by_v and img_by_v[v.id]:
                    var_img = img_by_v[v.id][0]
                    break

        if not var_img and isinstance(item.product_data, dict):
            var_img = item.product_data.get("image") or item.product_data.get("image_url")

        # Calculate price & stock
        item_price = float(matched_var.price) if (matched_var and matched_var.price is not None) else (float(p.selling_price) if (p and p.selling_price) else 0.0)
        item_mrp = float(matched_var.mrp) if (matched_var and matched_var.mrp) else (float(p.mrp) if (p and p.mrp) else None)
        item_stock = matched_var.stock if (matched_var and matched_var.stock is not None) else sum(v.stock or 0 for v in p_vars)

        if p:
            p_data = {
                "id": p.id,
                "name": p.name,
                "price": item_price,
                "original_price": item_mrp,
                "rating": float(getattr(p, "rating_cache", 0) or 0),
                "is_new": bool(getattr(p, "is_new", False)),
                "slug": p.slug or "",
                "image": var_img or "",
                "color": item_color or None,
                "selectedColor": item_color or None,
                "variant_id": item_variant_id,
                "size": item.size or (item.product_data.get("size") if isinstance(item.product_data, dict) else None),
                "stock": item_stock,
                "categoryId": p.category_id if hasattr(p, "category_id") else None,
            }
        elif item.product_data and isinstance(item.product_data, dict):
            p_data = {
                **item.product_data,
                "color": item_color or item.product_data.get("color"),
                "selectedColor": item_color or item.product_data.get("color"),
                "variant_id": item_variant_id,
            }

        res.append({
            "id": item.id,
            "user_id": item.user_id,
            "product_id": item.product_id,
            "variant_id": item_variant_id,
            "color": item_color or None,
            "size": item.size or None,
            "product_data": item.product_data,
            "created_at": item.created_at.isoformat() if hasattr(item.created_at, "isoformat") else str(item.created_at),
            "product": p_data,
        })
    return res

class WishlistListView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def get(self, request, user_id=None, pk=None):
        requested_uid = user_id or pk or request.user.id
        if str(requested_uid) != str(request.user.id) and not getattr(request.user, "is_admin_flag", False):
            return Response({"success": False, "message": "Forbidden: Cannot access another user's wishlist."}, status=status.HTTP_403_FORBIDDEN)

        items = Wishlist.objects.filter(user_id=requested_uid).order_by("-created_at")
        data = attach_wishlist_products(items)
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def post(self, request):
        body = request.data or {}
        user_id = body.get("userId")
        product_id = body.get("productId")
        variant_id = body.get("variantId") or body.get("variant_id")
        product = body.get("product") or {}
        color = body.get("color") or product.get("color") or product.get("selectedColor") or product.get("selected_color")
        size = body.get("size") or product.get("size") or product.get("selectedSize") or product.get("selected_size")

        effective_uid = request.user.id if not getattr(request.user, "is_admin_flag", False) else (user_id or request.user.id)
        if not effective_uid or not product_id:
            return Response({"success": False, "message": "User ID and Product ID are required."}, status=status.HTTP_400_BAD_REQUEST)

        # Resolve variant_id from color if missing
        if not variant_id and color:
            pivot = VariantValuePivot.objects.filter(
                variant__product_id=product_id,
                variable_value__label__iexact=str(color).strip()
            ).first()
            if pivot:
                variant_id = pivot.variant_id

        # Resolve color from variant_id if missing
        if variant_id and not color:
            pivot = VariantValuePivot.objects.filter(
                variant_id=variant_id,
                variable_value__variable__name__icontains="col"
            ).first()
            if pivot and pivot.variable_value:
                color = pivot.variable_value.label

        # Check existing by color or variant_id
        existing = None
        if color:
            existing = Wishlist.objects.filter(user_id=effective_uid, product_id=product_id, color__iexact=str(color).strip()).first()
        elif variant_id:
            existing = Wishlist.objects.filter(user_id=effective_uid, product_id=product_id, variant_id=variant_id).first()
        else:
            existing = Wishlist.objects.filter(user_id=effective_uid, product_id=product_id).first()

        if existing:
            [attached] = attach_wishlist_products([existing])
            return Response({
                "success": False,
                "message": "Already in wishlist",
                "data": attached
            }, status=status.HTTP_200_OK)

        # Build payload with color and variant_id
        p_data = {
            **product,
            "color": color,
            "selectedColor": color,
            "variant_id": variant_id,
            "size": size,
        } if isinstance(product, dict) else product or None

        item = Wishlist.objects.create(
            user_id=effective_uid,
            product_id=product_id,
            variant_id=variant_id or None,
            color=color or None,
            size=size or None,
            product_data=p_data
        )
        [attached] = attach_wishlist_products([item])
        return Response({
            "success": True,
            "message": "Added to wishlist",
            "data": attached
        }, status=status.HTTP_201_CREATED)

    def delete(self, request, user_id=None, pk=None):
        item_id = pk or user_id
        item = None
        if item_id:
            item = Wishlist.objects.filter(id=item_id).first()
        if not item:
            product_id = request.query_params.get("productId") or request.data.get("productId")
            color = request.query_params.get("color") or request.data.get("color")
            if product_id and color:
                item = Wishlist.objects.filter(user_id=request.user.id, product_id=product_id, color__iexact=str(color).strip()).first()
            elif product_id:
                item = Wishlist.objects.filter(user_id=request.user.id, product_id=product_id).first()

        if not item:
            return Response({"success": False, "message": "Wishlist item not found."}, status=status.HTTP_404_NOT_FOUND)

        if str(item.user_id) != str(request.user.id) and not getattr(request.user, "is_admin_flag", False):
            return Response({"success": False, "message": "Forbidden: Cannot delete another user's wishlist item."}, status=status.HTTP_403_FORBIDDEN)

        item.delete()
        return Response({"success": True, "message": "Removed from wishlist successfully."}, status=status.HTTP_200_OK)

class WishlistItemDetailView(WishlistListView):
    pass
