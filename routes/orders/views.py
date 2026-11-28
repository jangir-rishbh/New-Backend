import time
import random
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from middlewares.authenticate import IsAuthenticatedCustom
from db.models import Order, OrderItem, Address, ProductVariant, VariantSize, ProductInventory, Profile
from routes.orders.order_helpers import (
    normalize_payment_status,
    normalize_order_status,
    build_timeline_entry,
    restock_order,
)
from routes.addresses.views import format_address
from config.product_cache import (
    invalidate_product_cache,
    invalidate_catalog_cache,
    get_cache,
    set_cache,
    invalidate_user_orders_cache,
)

class OrderCreateView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        body = request.data or {}
        user_id = body.get("userId")
        
        if request.user:
            effective_uid = request.user.id if not getattr(request.user, "is_admin_flag", False) else (user_id or request.user.id)
        elif user_id:
            try:
                user_match = Profile.objects.filter(id=int(user_id)).first()
                if user_match:
                    effective_uid = user_match.id
                else:
                    return Response({
                        "success": False,
                        "code": "USER_NOT_FOUND",
                        "message": "User not found."
                    }, status=status.HTTP_404_NOT_FOUND)
            except (ValueError, TypeError):
                return Response({
                    "success": False,
                    "code": "INVALID_USER_ID",
                    "message": "Invalid userId."
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                "success": False,
                "code": "TOKEN_MISSING",
                "message": "Authentication required: Please provide a valid Bearer token."
            }, status=status.HTTP_401_UNAUTHORIZED)

        address_id = body.get("addressId")
        address_obj = body.get("address")
        items = body.get("products") or body.get("items") or []
        payment_method = body.get("paymentMethod")
        total_amount = body.get("totalAmount")

        if not items or not payment_method or not total_amount:
            return Response({
                "success": False,
                "message": "items, paymentMethod, and valid totalAmount are required"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Resolve address
        addr_exists = Address.objects.filter(id=address_id).exists() if address_id else False
        if (not address_id or not addr_exists) and address_obj:
            house_no = address_obj.get("houseNo") or address_obj.get("addressLine") or address_obj.get("address_line1") or ""
            road_area = address_obj.get("roadArea") or address_obj.get("locality") or address_obj.get("address_line2") or ""
            created_addr = Address.objects.create(
                user_id=effective_uid,
                full_name=address_obj.get("fullName", "") or address_obj.get("name", ""),
                phone=address_obj.get("phone", ""),
                alt_phone=address_obj.get("altPhone"),
                house_no=house_no,
                road_area=road_area,
                address_line1=", ".join(filter(None, [house_no, road_area])) or house_no or "Default Address",
                landmark=address_obj.get("landmark"),
                address_type="office" if address_obj.get("addressType") in ("office", "work") else "home",
                city=address_obj.get("city", ""),
                state=address_obj.get("state", ""),
                pincode=address_obj.get("pincode", ""),
                country=address_obj.get("country", "India"),
                is_default=bool(address_obj.get("isDefault", False))
            )
            address_id = created_addr.id

        if not address_id:
            return Response({"success": False, "message": "Valid address is required."}, status=status.HTTP_400_BAD_REQUEST)

        norm_pm = str(payment_method).upper()
        norm_ps = "Paid" if norm_pm == "RAZORPAY" else "Pending"
        norm_os = "Placed" if norm_pm == "RAZORPAY" else "Pending"

        order_id = str(int(time.time() * 1000)) + str(random.randint(100, 999))

        timeline = [
            build_timeline_entry("Placed", f"Order placed via {payment_method}", actor="customer")
        ]

        order = Order.objects.create(
            id=order_id,
            user_id=effective_uid,
            address_id=address_id,
            payment_method=payment_method,
            payment_status=norm_ps,
            order_status=norm_os,
            total_amount=total_amount,
            razorpay_order_id=body.get("razorpayOrderId"),
            razorpay_payment_id=body.get("razorpayPaymentId"),
            timeline=timeline,
            notes=[],
            shipment={},
            refunds=[]
        )

        ordered_snapshot_items = []
        affected_product_ids = set()

        for it in items:
            raw_var_id = it.get("variantId") or it.get("variant_id") or it.get("id")
            qty = int(it.get("quantity", 1))
            price = float(it.get("price") or it.get("priceAtPurchase") or it.get("sellingPrice") or 0)
            sz_name = it.get("selectedSize") or it.get("size") or it.get("sizeName") or ""

            if raw_var_id:
                try:
                    var_id = int(raw_var_id)
                    OrderItem.objects.create(
                        order=order,
                        variant_id=var_id,
                        quantity=qty,
                        price_at_purchase=price,
                        size_name=sz_name or None,
                    )
                    variant_row = ProductVariant.objects.filter(id=var_id).first()
                    prod_id = variant_row.product_id if variant_row else None
                    if prod_id:
                        affected_product_ids.add(prod_id)

                    # Deduct VariantSize stock
                    if sz_name:
                        vs = VariantSize.objects.filter(variant_id=var_id, size_name__iexact=str(sz_name).strip()).first()
                        if vs:
                            vs.stock = max(0, (vs.stock or 0) - qty)
                            vs.save(update_fields=["stock"])

                    # Deduct ProductVariant stock
                    if variant_row:
                        curr_stock = variant_row.stock or 0
                        variant_row.stock = max(0, curr_stock - qty)
                        variant_row.save(update_fields=["stock"])

                    # Deduct ProductInventory stock_quantity
                    if prod_id:
                        inv = ProductInventory.objects.filter(product_id=prod_id).first()
                        if inv:
                            inv.stock_quantity = max(0, (inv.stock_quantity or 0) - qty)
                            inv.save(update_fields=["stock_quantity"])

                    ordered_snapshot_items.append({
                        "variant_id": var_id,
                        "product_id": prod_id,
                        "size": sz_name,
                        "quantity": qty,
                        "price": price,
                    })
                except Exception as var_err:
                    print(f"Error processing order item variant {raw_var_id}:", var_err)

        if ordered_snapshot_items:
            notes = list(order.notes or [])
            notes.append({
                "type": "order_items_snapshot",
                "items": ordered_snapshot_items,
            })
            order.notes = notes
            order.save(update_fields=["notes"])

        # Clean up purchased items from user's Cart in database
        try:
            from db.models import Cart
            cart_item_ids = [it.get("cartItemId") or it.get("cart_item_id") for it in items if (it.get("cartItemId") or it.get("cart_item_id"))]
            if cart_item_ids:
                Cart.objects.filter(id__in=cart_item_ids, user_id=effective_uid).delete()
            else:
                for it in items:
                    v_id = it.get("variantId") or it.get("variant_id") or it.get("id")
                    s_name = it.get("selectedSize") or it.get("size") or it.get("sizeName")
                    if v_id:
                        qs_del = Cart.objects.filter(user_id=effective_uid, variant_id=v_id)
                        if s_name:
                            qs_del = qs_del.filter(size__iexact=str(s_name).strip())
                        qs_del.delete()
        except Exception as cart_del_err:
            print("Cart cleanup error on order creation:", cart_del_err)

        # Invalidate caches for affected products & catalog
        for pid in affected_product_ids:
            try:
                invalidate_product_cache(pid)
            except Exception:
                pass
        try:
            invalidate_catalog_cache()
        except Exception:
            pass
        try:
            invalidate_user_orders_cache(order.user_id)
        except Exception:
            pass

        formatted_order = {
            "id": str(order.id),
            "order_id": str(order.id),
            "orderNumber": f"#{order.id}",
            "userId": order.user_id,
            "user_id": order.user_id,
            "addressId": order.address_id,
            "address_id": order.address_id,
            "total_amount": float(order.total_amount),
            "totalAmount": float(order.total_amount),
            "payment_method": order.payment_method,
            "paymentMethod": order.payment_method,
            "payment_status": order.payment_status,
            "paymentStatus": order.payment_status,
            "order_status": order.order_status,
            "orderStatus": order.order_status,
            "createdAt": order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at),
            "created_at": order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at),
        }

        return Response({
            "success": True,
            "message": "Order created successfully",
            "data": formatted_order
        }, status=status.HTTP_201_CREATED)

def models_f_deduct(field_name, amount):
    from django.db.models import F
    return F(field_name) - amount

class MyOrdersListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        from db.models import VariantImage, VariantSize, VariantValuePivot
        query_uid = request.query_params.get("userId")
        if request.user:
            user_id = request.user.id
            if query_uid and str(query_uid) != str(request.user.id) and not getattr(request.user, "is_admin_flag", False):
                return Response({"success": False, "message": "Forbidden: Cannot access another user's orders."}, status=status.HTTP_403_FORBIDDEN)
        elif query_uid:
            try:
                user_id = int(query_uid)
            except (ValueError, TypeError):
                return Response({"success": False, "message": "Invalid userId."}, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                "success": False,
                "code": "TOKEN_MISSING",
                "message": "Authentication required: Please provide a valid Bearer token or userId."
            }, status=status.HTTP_401_UNAUTHORIZED)
        # 1. Check Redis Cache for instantaneous response (sub-2ms)
        cache_key = f"user:orders:{user_id}"
        cached = get_cache(cache_key)
        if cached is not None:
            return Response({"success": True, "data": cached}, status=status.HTTP_200_OK)

        # 2. Bulk Fetch All Orders with address for User (1 query)
        orders = list(Order.objects.filter(user_id=user_id).select_related("address").order_by("-created_at"))
        if not orders:
            set_cache(cache_key, [], ttl=300)
            return Response({"success": True, "data": []}, status=status.HTTP_200_OK)

        order_ids = [o.id for o in orders]

        # 3. Bulk Fetch All OrderItems with variant & product (1 query)
        order_items = list(OrderItem.objects.filter(order_id__in=order_ids).select_related("variant__product"))

        # Group items by order_id
        items_by_order = {}
        for it in order_items:
            items_by_order.setdefault(it.order_id, []).append(it)

        # 4. Collect unique variant_ids
        variant_ids = list({it.variant_id for it in order_items if it.variant_id})

        # 5. Bulk Fetch Variant Images (1 query)
        images_map = {}
        if variant_ids:
            for img in VariantImage.objects.filter(variant_id__in=variant_ids).order_by("variant_id", "sort_order"):
                if img.variant_id not in images_map:
                    images_map[img.variant_id] = img.image_url

        # 6. Bulk Fetch Variant Sizes (1 query)
        sizes_map = {}
        if variant_ids:
            for sz in VariantSize.objects.filter(variant_id__in=variant_ids):
                if sz.variant_id not in sizes_map:
                    sizes_map[sz.variant_id] = sz.size_name

        # 7. Bulk Fetch Variant Colors (1 query)
        colors_map = {}
        if variant_ids:
            pivots = VariantValuePivot.objects.filter(variant_id__in=variant_ids).select_related("variable_value")
            for piv in pivots:
                if piv.variant_id not in colors_map and piv.variable_value:
                    colors_map[piv.variant_id] = piv.variable_value.label

        # 8. Assemble formatted response in-memory in ~1ms
        data = []
        for o in orders:
            o_items = items_by_order.get(o.id, [])
            formatted_items = []
            for it in o_items:
                v = it.variant
                prod = v.product if v else None
                img_url = images_map.get(it.variant_id, "")
                selected_size = it.size_name or "Standard"
                if selected_size == "Standard" and it.variant_id:
                    selected_size = sizes_map.get(it.variant_id, "Standard")

                selected_color = getattr(it, "color", None) or "Default"
                if (selected_color == "Default" or not selected_color) and it.variant_id:
                    selected_color = colors_map.get(it.variant_id, "Default")

                title = prod.name if prod else "Product"
                qty = int(it.quantity or 1)
                price = float(it.price_at_purchase or 0.0)

                formatted_items.append({
                    "id": it.id,
                    "variantId": it.variant_id,
                    "productId": prod.id if prod else 0,
                    "title": title,
                    "name": title,
                    "image": img_url,
                    "quantity": qty,
                    "price": price,
                    "priceAtPurchase": price,
                    "subtotal": price * qty,
                    "selectedSize": selected_size,
                    "selectedColor": selected_color,
                    "productName": title,
                })

            addr_data = format_address(o.address)
            data.append({
                "id": o.id,
                "orderNumber": f"#{o.id}",
                "userId": o.user_id,
                "totalAmount": float(o.total_amount),
                "paymentMethod": o.payment_method,
                "paymentStatus": o.payment_status,
                "orderStatus": o.order_status,
                "timeline": o.timeline,
                "shipment": o.shipment,
                "address": addr_data,
                "shippingAddress": addr_data,
                "createdAt": o.created_at.isoformat() if hasattr(o.created_at, "isoformat") else str(o.created_at),
                "items": formatted_items,
                "products": formatted_items,
            })

        # Save to Redis with 1-hour TTL
        set_cache(cache_key, data, ttl=3600)

        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

class OrderDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, order_id):
        from db.models import VariantImage, VariantSize, VariantValuePivot
        order = Order.objects.filter(id=order_id).select_related("address").first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        req_uid = str(request.user.id) if request.user else str(request.query_params.get("userId", ""))
        is_admin = getattr(request.user, "is_admin_flag", False) if request.user else False

        if not request.user and not req_uid:
            return Response({
                "success": False,
                "code": "TOKEN_MISSING",
                "message": "Authentication required: Please provide a valid Bearer token."
            }, status=status.HTTP_401_UNAUTHORIZED)

        if not is_admin and str(order.user_id) != req_uid:
            return Response({"success": False, "message": "Forbidden: Cannot access another user's order."}, status=status.HTTP_403_FORBIDDEN)

        items = OrderItem.objects.filter(order=order).select_related("variant__product")
        formatted_items = []
        for it in items:
            v = it.variant
            prod = v.product if v else None
            img_url = ""
            if v:
                img = VariantImage.objects.filter(variant_id=v.id).order_by("sort_order").first()
                if img:
                    img_url = img.image_url
            selected_size = it.size_name or "Standard"
            if selected_size == "Standard" and v:
                sz = VariantSize.objects.filter(variant_id=v.id).first()
                if sz:
                    selected_size = sz.size_name
            selected_color = "Default"
            if v:
                piv = VariantValuePivot.objects.filter(variant_id=v.id).select_related("variable_value").first()
                if piv and piv.variable_value:
                    selected_color = piv.variable_value.label

            title = prod.name if prod else "Product"
            qty = int(it.quantity or 1)
            price = float(it.price_at_purchase or 0.0)

            formatted_items.append({
                "id": it.id,
                "variantId": it.variant_id,
                "productId": prod.id if prod else 0,
                "title": title,
                "name": title,
                "image": img_url,
                "quantity": qty,
                "price": price,
                "priceAtPurchase": price,
                "subtotal": price * qty,
                "lineTotal": price * qty,
                "selectedSize": selected_size,
                "selectedColor": selected_color,
                "productName": title,
            })

        addr_data = format_address(order.address)
        data = {
            "id": order.id,
            "orderNumber": f"#{order.id}",
            "userId": order.user_id,
            "totalAmount": float(order.total_amount),
            "paymentMethod": order.payment_method,
            "paymentStatus": order.payment_status,
            "orderStatus": order.order_status,
            "timeline": order.timeline,
            "shipment": order.shipment,
            "address": addr_data,
            "shippingAddress": addr_data,
            "createdAt": order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at),
            "items": formatted_items,
            "products": formatted_items,
        }
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

class OrderCancelView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, order_id):
        order = Order.objects.filter(id=order_id).first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        req_uid = str(request.user.id) if request.user else str((request.data or {}).get("userId", ""))
        is_admin = getattr(request.user, "is_admin_flag", False) if request.user else False

        if not request.user and not req_uid:
            return Response({"success": False, "code": "TOKEN_MISSING", "message": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        if not is_admin and str(order.user_id) != req_uid:
            return Response({"success": False, "message": "Forbidden: Cannot cancel another user's order."}, status=status.HTTP_403_FORBIDDEN)

        if order.order_status in ("Shipped", "Out for Delivery", "Delivered", "Cancelled", "Refunded"):
            return Response({"success": False, "message": f"Order cannot be cancelled in status: {order.order_status}"}, status=status.HTTP_400_BAD_REQUEST)

        order.order_status = "Cancelled"
        timeline = list(order.timeline or [])
        timeline.append(build_timeline_entry("Cancelled", "Order cancelled by customer", actor="customer"))
        order.timeline = timeline
        order.save()

        # Restore inventory
        restock_order(order, actor="customer")
        invalidate_user_orders_cache(order.user_id)

        return Response({"success": True, "message": "Order cancelled successfully.", "data": {"id": order.id, "status": "Cancelled"}}, status=status.HTTP_200_OK)

class OrderReturnView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, order_id):
        order = Order.objects.filter(id=order_id).first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        req_uid = str(request.user.id) if request.user else str((request.data or {}).get("userId", ""))
        is_admin = getattr(request.user, "is_admin_flag", False) if request.user else False

        if not request.user and not req_uid:
            return Response({"success": False, "code": "TOKEN_MISSING", "message": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        if not is_admin and str(order.user_id) != req_uid:
            return Response({"success": False, "message": "Forbidden: Cannot return another user's order."}, status=status.HTTP_403_FORBIDDEN)

        if order.order_status != "Delivered":
            return Response({"success": False, "message": "Only delivered orders can be returned."}, status=status.HTTP_400_BAD_REQUEST)

        timeline = list(order.timeline or [])
        timeline.append(build_timeline_entry("Return Requested", "Customer requested return", actor="customer"))
        order.timeline = timeline
        order.save()
        invalidate_user_orders_cache(order.user_id)

        return Response({"success": True, "message": "Return request submitted successfully.", "data": {"id": order.id}}, status=status.HTTP_200_OK)

