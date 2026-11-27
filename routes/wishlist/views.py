from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.authenticate import IsAuthenticatedCustom
from db.models import Wishlist, Product, ProductVariant, VariantImage

def attach_wishlist_products(items):
    prod_ids = [item.product_id for item in items if item.product_id]
    products = {p.id: p for p in Product.objects.filter(id__in=prod_ids)} if prod_ids else {}

    # Batch query variants and images for these products
    images_by_product = {}
    stock_by_product = {}
    if prod_ids:
        try:
            variants = list(ProductVariant.objects.filter(product_id__in=prod_ids).order_by("sort_order", "id"))
            v_by_prod = {}
            v_ids = []
            for v in variants:
                v_by_prod.setdefault(v.product_id, []).append(v)
                v_ids.append(v.id)
                stock_by_product[v.product_id] = stock_by_product.get(v.product_id, 0) + (v.stock or 0)

            if v_ids:
                images = VariantImage.objects.filter(variant_id__in=v_ids).order_by("sort_order", "id")
                img_by_v = {}
                for img in images:
                    url = (img.image_url or "").strip()
                    if url and "example.com" not in url and (url.startswith("http://") or url.startswith("https://")):
                        img_by_v.setdefault(img.variant_id, []).append(url)

                for pid, p_vars in v_by_prod.items():
                    first_img = None
                    for v in p_vars:
                        if v.id in img_by_v and img_by_v[v.id]:
                            first_img = img_by_v[v.id][0]
                            break
                    if first_img:
                        images_by_product[pid] = first_img
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning("Failed to batch fetch wishlist product images: %s", e)

    res = []
    for item in items:
        p = products.get(item.product_id)
        p_data = None
        if p:
            img = images_by_product.get(p.id)
            if not img and isinstance(item.product_data, dict):
                img = item.product_data.get("image") or item.product_data.get("image_url")

            p_data = {
                "id": p.id,
                "name": p.name,
                "price": float(p.selling_price) if p.selling_price else 0.0,
                "original_price": float(p.mrp) if p.mrp else None,
                "rating": float(getattr(p, "rating_cache", 0) or 0),
                "is_new": bool(getattr(p, "is_new", False)),
                "slug": p.slug or "",
                "image": img or "",
                "stock": stock_by_product.get(p.id, 0),
                "categoryId": p.category_id if hasattr(p, "category_id") else None,
            }
        elif item.product_data and isinstance(item.product_data, dict):
            p_data = item.product_data

        res.append({
            "id": item.id,
            "user_id": item.user_id,
            "product_id": item.product_id,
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
        product = body.get("product")

        effective_uid = request.user.id if not getattr(request.user, "is_admin_flag", False) else (user_id or request.user.id)
        if not effective_uid or not product_id:
            return Response({"success": False, "message": "User ID and Product ID are required."}, status=status.HTTP_400_BAD_REQUEST)

        existing = Wishlist.objects.filter(user_id=effective_uid, product_id=product_id).first()
        if existing:
            [attached] = attach_wishlist_products([existing])
            return Response({
                "success": False,
                "message": "Already in wishlist",
                "data": attached
            }, status=status.HTTP_200_OK)

        item = Wishlist.objects.create(
            user_id=effective_uid,
            product_id=product_id,
            product_data=product or None
        )
        [attached] = attach_wishlist_products([item])
        return Response({
            "success": True,
            "message": "Added to wishlist",
            "data": attached
        }, status=status.HTTP_201_CREATED)

    def delete(self, request, user_id=None, pk=None):
        item_id = pk or user_id
        item = Wishlist.objects.filter(id=item_id).first()
        if not item:
            return Response({"success": False, "message": "Wishlist item not found."}, status=status.HTTP_404_NOT_FOUND)

        if str(item.user_id) != str(request.user.id) and not getattr(request.user, "is_admin_flag", False):
            return Response({"success": False, "message": "Forbidden: Cannot delete another user's wishlist item."}, status=status.HTTP_403_FORBIDDEN)

        item.delete()
        return Response({"success": True, "message": "Removed from wishlist successfully."}, status=status.HTTP_200_OK)

class WishlistItemDetailView(WishlistListView):
    pass

