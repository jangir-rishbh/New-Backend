import os
import hmac
import hashlib
import time
import random
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from middlewares.authenticate import IsAuthenticatedCustom
from db.models import (
    Order,
    OrderItem,
    Address,
    Product,
    ProductVariant,
    VariantSize,
    ProductInventory,
    Profile,
)
from utils.product_helpers import fetch_delivery_flags_by_product_ids, resolve_category_info
from utils.delivery_engine import evaluate_delivery
from routes.orders.order_helpers import (
    normalize_payment_status,
    normalize_order_status,
    build_timeline_entry,
    restock_order,
)
from routes.addresses.views import format_address
from config.product_cache import (
    ENV_PREFIX,
    invalidate_product_cache,
    invalidate_catalog_cache,
    invalidate_dashboard_cache,
    get_cache,
    set_cache,
    invalidate_user_orders_cache,
)

class OrderCreateView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def post(self, request):
        body = request.data or {}
        user_id = body.get("userId")
        is_admin = getattr(request.user, "is_admin_flag", False)

        if is_admin and user_id:
            try:
                user_match = Profile.objects.filter(id=int(user_id)).first()
                if not user_match:
                    return Response({
                        "success": False,
                        "code": "USER_NOT_FOUND",
                        "message": "User not found."
                    }, status=status.HTTP_404_NOT_FOUND)
                effective_uid = user_match.id
            except (ValueError, TypeError):
                return Response({
                    "success": False,
                    "code": "INVALID_USER_ID",
                    "message": "Invalid userId."
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            if user_id and str(user_id) != str(request.user.id):
                return Response({
                    "success": False,
                    "message": "Forbidden: Cannot create order for another user."
                }, status=status.HTTP_403_FORBIDDEN)
            effective_uid = request.user.id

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
        norm_os = "Placed"

        rzp_order_id = body.get("razorpayOrderId")
        rzp_payment_id = body.get("razorpayPaymentId")
        rzp_signature = body.get("razorpaySignature")

        if norm_pm == "RAZORPAY":
            if not rzp_order_id or not rzp_payment_id:
                return Response(
                    {
                        "success": False,
                        "code": "RAZORPAY_PAYMENT_MISSING",
                        "message": "Razorpay payment reference is required before creating a prepaid order.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            existing_order = Order.objects.filter(razorpay_payment_id=rzp_payment_id).first()
            if existing_order:
                if str(existing_order.user_id) == str(effective_uid):
                    return Response(
                        {
                            "success": True,
                            "message": "Order already recorded for this payment.",
                            "data": serialize_customer_order(existing_order),
                        },
                        status=status.HTTP_200_OK,
                    )
                return Response(
                    {"success": False, "message": "Duplicate payment reference."},
                    status=status.HTTP_409_CONFLICT,
                )
            rzp_secret = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
            if rzp_signature and rzp_secret:
                msg = f"{rzp_order_id}|{rzp_payment_id}".encode("utf-8")
                expected = hmac.new(rzp_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
                if not hmac.compare_digest(expected, str(rzp_signature).strip()):
                    return Response(
                        {
                            "success": False,
                            "code": "INVALID_PAYMENT_SIGNATURE",
                            "message": "Invalid Razorpay payment signature.",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        try:
            client_total = float(total_amount)
        except (TypeError, ValueError):
            return Response(
                {"success": False, "message": "Invalid totalAmount."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order = None
        ordered_snapshot_items = []
        affected_product_ids = set()

        with transaction.atomic():
            resolved_items = []
            computed_subtotal = 0.0
            total_qty = 0

            for it in items:
                raw_var_id = it.get("variantId") or it.get("variant_id")
                raw_prod_id = it.get("productId") or it.get("product_id") or it.get("id")
                try:
                    qty = int(it.get("quantity", 1))
                except (TypeError, ValueError):
                    qty = 0
                if qty < 1:
                    return Response(
                        {"success": False, "message": "Item quantity must be at least 1."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                sz_name = str(it.get("selectedSize") or it.get("size") or it.get("sizeName") or "").strip()

                variant_row = None
                if raw_var_id:
                    try:
                        variant_row = (
                            ProductVariant.objects.select_for_update()
                            .select_related("product")
                            .filter(id=int(raw_var_id))
                            .first()
                        )
                    except (TypeError, ValueError):
                        variant_row = None
                if variant_row is None and raw_prod_id:
                    try:
                        variant_row = (
                            ProductVariant.objects.select_for_update()
                            .select_related("product")
                            .filter(product_id=int(raw_prod_id))
                            .order_by("sort_order", "id")
                            .first()
                        )
                    except (TypeError, ValueError):
                        variant_row = None

                if not variant_row:
                    return Response(
                        {"success": False, "message": "One or more ordered products are no longer available."},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                prod_row = variant_row.product
                prod_id = variant_row.product_id
                if prod_row and str(prod_row.status or "active").lower() in ("draft", "archived", "inactive"):
                    return Response(
                        {"success": False, "message": f"{prod_row.name} is currently unavailable."},
                        status=status.HTTP_409_CONFLICT,
                    )

                # Check & lock VariantSize row when applicable
                vs_row = None
                if sz_name and sz_name.upper() != "N/A":
                    vs_row = (
                        VariantSize.objects.select_for_update()
                        .filter(variant_id=variant_row.id, size_name__iexact=sz_name)
                        .first()
                    )

                if vs_row is not None:
                    avail_sz = int(vs_row.stock or 0)
                    if avail_sz < qty:
                        prod_label = prod_row.name if prod_row else f"Product #{prod_id}"
                        return Response(
                            {
                                "success": False,
                                "code": "INSUFFICIENT_STOCK",
                                "message": f"Only {avail_sz} pc(s) available for {prod_label} (Size {sz_name}).",
                            },
                            status=status.HTTP_409_CONFLICT,
                        )
                else:
                    avail_var = int(variant_row.stock or 0)
                    if avail_var < qty:
                        prod_label = prod_row.name if prod_row else f"Product #{prod_id}"
                        return Response(
                            {
                                "success": False,
                                "code": "INSUFFICIENT_STOCK",
                                "message": f"Only {avail_var} pc(s) available for {prod_label}.",
                            },
                            status=status.HTTP_409_CONFLICT,
                        )

                # Authoritative server-side unit price lookup (size price -> variant price -> product price)
                unit_price = None
                if vs_row is not None and vs_row.price is not None and float(vs_row.price) > 0:
                    unit_price = float(vs_row.price)
                if (unit_price is None or unit_price <= 0) and variant_row.price is not None and float(variant_row.price) > 0:
                    unit_price = float(variant_row.price)
                if (unit_price is None or unit_price <= 0) and prod_row and prod_row.selling_price is not None:
                    unit_price = float(prod_row.selling_price)
                unit_price = float(unit_price or 0)

                computed_subtotal += unit_price * qty
                total_qty += qty
                if prod_id:
                    affected_product_ids.add(prod_id)
                resolved_items.append((variant_row, vs_row, prod_id, sz_name, qty, unit_price))

            # Authoritative location serviceability, COD eligibility, delivery fee & ETA check
            addr_row = Address.objects.filter(id=address_id).first()
            pin_val = addr_row.pincode if addr_row else (address_obj.get("pincode", "") if isinstance(address_obj, dict) else "")
            city_val = addr_row.city if addr_row else (address_obj.get("city", "") if isinstance(address_obj, dict) else "")
            state_val = addr_row.state if addr_row else (address_obj.get("state", "") if isinstance(address_obj, dict) else "")

            delivery_eval = evaluate_delivery(
                pincode=pin_val,
                city=city_val,
                state=state_val,
                product_ids=list(affected_product_ids),
                subtotal=computed_subtotal,
                total_qty=total_qty,
            )

            if not delivery_eval.get("serviceable"):
                return Response(
                    {
                        "success": False,
                        "code": "LOCATION_NOT_SERVICEABLE",
                        "message": delivery_eval.get("message") or "Delivery is not available at this address.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if str(payment_method).strip().lower() == "cod" and not delivery_eval.get("codAvailable", True):
                return Response(
                    {
                        "success": False,
                        "code": "COD_NOT_AVAILABLE",
                        "message": delivery_eval.get("codUnavailableReason") or "Cash on Delivery is not available for this order.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            server_shipping = 0.0
            cod_fee = float(delivery_eval.get("codFee") or 0.0) if str(payment_method).strip().lower() == "cod" else 0.0
            authoritative_total = round(computed_subtotal + server_shipping + cod_fee, 2)

            if abs(client_total - authoritative_total) > 2.0:
                return Response(
                    {
                        "success": False,
                        "code": "PRICE_MISMATCH",
                        "message": f"Order total mismatch (expected ₹{authoritative_total:.0f}, received ₹{client_total:.0f}). Please refresh your bag.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            order_id = str(int(time.time() * 1000)) + str(random.randint(100, 999))
            timeline = [
                build_timeline_entry("Placed", f"Order placed via {payment_method}", actor="customer")
            ]
            initial_shipment = {
                "courier": delivery_eval.get("courier") or "Delhivery",
                "statusCode": delivery_eval.get("statusCode") or "SERVICEABLE",
                "dateSource": delivery_eval.get("dateSource") or "delhivery_tat",
                "mot": delivery_eval.get("mot") or "S",
                "tatDays": delivery_eval.get("tatDays"),
                "deliveryDays": delivery_eval.get("deliveryDays"),
                "expectedDispatchDate": delivery_eval.get("expectedDispatchDate"),
                "expectedDispatchLabel": delivery_eval.get("expectedDispatchLabel"),
                "estimatedDelivery": delivery_eval.get("estimatedDelivery"),
                "estimatedDeliveryStart": delivery_eval.get("estimatedDeliveryStart"),
                "estimatedDeliveryRange": delivery_eval.get("estimatedDeliveryRange"),
                "serviceablePincode": pin_val or "",
                "shippingFee": 0.0,
                "codFee": cod_fee,
            }

            order = Order.objects.create(
                id=order_id,
                user_id=effective_uid,
                address_id=address_id,
                payment_method=payment_method,
                payment_status=norm_ps,
                order_status=norm_os,
                total_amount=authoritative_total,
                razorpay_order_id=body.get("razorpayOrderId"),
                razorpay_payment_id=body.get("razorpayPaymentId"),
                timeline=timeline,
                notes=[],
                shipment=initial_shipment,
                refunds=[]
            )

            for variant_row, vs_row, prod_id, sz_name, qty, unit_price in resolved_items:
                OrderItem.objects.create(
                    order=order,
                    variant_id=variant_row.id,
                    quantity=qty,
                    price_at_purchase=unit_price,
                    size_name=sz_name or None,
                )

                if vs_row is not None:
                    vs_row.stock = max(0, int(vs_row.stock or 0) - qty)
                    vs_row.save(update_fields=["stock"])

                variant_row.stock = max(0, int(variant_row.stock or 0) - qty)
                variant_row.save(update_fields=["stock"])

                if prod_id:
                    inv = ProductInventory.objects.select_for_update().filter(product_id=prod_id).first()
                    if inv:
                        inv.stock_quantity = max(0, int(inv.stock_quantity or 0) - qty)
                        inv.stock_status = "in_stock" if inv.stock_quantity > 0 else "out_of_stock"
                        inv.save(update_fields=["stock_quantity", "stock_status"])

                ordered_snapshot_items.append({
                    "variant_id": variant_row.id,
                    "product_id": prod_id,
                    "size": sz_name,
                    "quantity": qty,
                    "price": unit_price,
                })

        if ordered_snapshot_items:
            notes = list(order.notes or [])
            notes.append({
                "type": "order_items_snapshot",
                "items": ordered_snapshot_items,
            })
            order.notes = notes
            order.save(update_fields=["notes"])

        # Clean up purchased items from user's Cart in database (skip if explicit direct buy without cartItemId)
        try:
            from db.models import Cart
            cart_item_ids = [it.get("cartItemId") or it.get("cart_item_id") for it in items if (it.get("cartItemId") or it.get("cart_item_id"))]
            if cart_item_ids:
                Cart.objects.filter(id__in=cart_item_ids, user_id=effective_uid).delete()
            elif not bool(body.get("isDirectBuy")):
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

        # Invalidate caches for affected products, catalog, dashboard & user orders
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
            invalidate_dashboard_cache()
        except Exception:
            pass
        try:
            invalidate_user_orders_cache(order.user_id)
        except Exception:
            pass

        formatted_order = serialize_customer_order(order)

        return Response({
            "success": True,
            "message": "Order created successfully",
            "data": formatted_order
        }, status=status.HTTP_201_CREATED)

def models_f_deduct(field_name, amount):
    from django.db.models import F
    return F(field_name) - amount

def _extract_order_fees(raw_shipment, total_val, subtotal_val):
    if isinstance(raw_shipment, dict) and ("shippingFee" in raw_shipment or "codFee" in raw_shipment):
        ship_fee = round(max(0.0, float(raw_shipment.get("shippingFee") or 0.0)), 2)
        cod_fee = round(max(0.0, float(raw_shipment.get("codFee") or 0.0)), 2)
        return ship_fee, cod_fee
    return round(max(0.0, float(total_val or 0.0) - float(subtotal_val or 0.0)), 2), 0.0


def sanitize_customer_shipment(raw_shipment):
    """Exposes only courier/tracking/ETA fields to customers, stripping dispatchNote & internal flags."""
    if not isinstance(raw_shipment, dict):
        return {}
    safe = {}
    for key in (
        "carrier",
        "trackingNumber",
        "trackingUrl",
        "estimatedDelivery",
        "estimatedDeliveryStart",
        "estimatedDeliveryRange",
        "zoneName",
        "serviceablePincode",
        "minDeliveryDays",
        "maxDeliveryDays",
        "shippingFee",
        "codFee",
        "updatedAt",
    ):
        val = raw_shipment.get(key)
        if val is not None and val != "":
            safe[key] = val
    return safe


def sanitize_customer_timeline(raw_timeline):
    """Filters out internal-only timeline events (e.g. Restocked) and strips internal actor metadata."""
    if not isinstance(raw_timeline, list):
        return []
    safe = []
    for idx, ev in enumerate(raw_timeline):
        if not isinstance(ev, dict):
            continue
        status_norm = str(ev.get("status") or "").strip().lower()
        if ev.get("isInternal") or ev.get("isPrivate") or status_norm in ("restocked", "internal note", "audit"):
            continue
        safe.append({
            "id": str(ev.get("id") or f"evt-{idx + 1}"),
            "status": ev.get("status") or "",
            "message": ev.get("customerMessage") or ev.get("message") or "Order update",
            "timestamp": ev.get("timestamp") or ev.get("createdAt") or ev.get("time") or "",
        })
    return safe


def sanitize_customer_refunds(raw_refunds):
    """Formats refunds cleanly for customer display without internal admin-only remarks."""
    if not isinstance(raw_refunds, list):
        return []
    safe = []
    for r in raw_refunds:
        if not isinstance(r, dict):
            continue
        safe.append({
            "id": r.get("id") or "",
            "amount": float(r.get("amount", 0) or 0),
            "reason": r.get("customerReason") or ("Refund processed" if r.get("isReasonInternal") else (r.get("reason") or "Refund processed")),
            "status": r.get("status") or "Success",
            "createdAt": r.get("createdAt") or "",
        })
    return safe


class MyOrdersListView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def get(self, request):
        query_uid = request.query_params.get("userId")
        is_admin = getattr(request.user, "is_admin_flag", False)
        if query_uid and str(query_uid) != str(request.user.id):
            if not is_admin:
                return Response({"success": False, "message": "Forbidden: Cannot access another user's orders."}, status=status.HTTP_403_FORBIDDEN)
            try:
                user_id = int(query_uid)
            except (ValueError, TypeError):
                return Response({"success": False, "message": "Invalid userId."}, status=status.HTTP_400_BAD_REQUEST)
        else:
            user_id = request.user.id
        # 1. Check Redis Cache for instantaneous response (environment-prefixed)
        cache_key = f"{ENV_PREFIX}:user:orders:{user_id}"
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

        # 4. Preload images, sizes, variant/product-filter colors in 4 bulk queries
        lookups = _preload_order_item_lookups(order_items)

        # 5. Assemble formatted response in-memory in ~1ms
        data = []
        for o in orders:
            o_items = items_by_order.get(o.id, [])
            formatted_items = [_format_customer_order_item(it, lookups) for it in o_items]

            addr_data = format_address(o.address)
            subtotal_val = sum(x["subtotal"] for x in formatted_items)
            total_val = float(o.total_amount)
            shipping_fee_val, cod_fee_val = _extract_order_fees(o.shipment, total_val, subtotal_val)
            refunds_list = sanitize_customer_refunds(o.refunds)
            data.append({
                "id": o.id,
                "orderNumber": f"#{o.id}",
                "userId": o.user_id,
                "subtotal": subtotal_val,
                "shippingFee": shipping_fee_val,
                "codFee": cod_fee_val,
                "totalAmount": total_val,
                "paymentMethod": o.payment_method,
                "paymentStatus": o.payment_status,
                "orderStatus": o.order_status,
                "razorpayOrderId": o.razorpay_order_id,
                "razorpayPaymentId": o.razorpay_payment_id,
                "timeline": sanitize_customer_timeline(o.timeline),
                "shipment": sanitize_customer_shipment(o.shipment),
                "refunds": refunds_list,
                "totalRefunded": round(sum(float(r.get("amount", 0) or 0) for r in refunds_list), 2),
                "address": addr_data,
                "shippingAddress": addr_data,
                "createdAt": o.created_at.isoformat() if hasattr(o.created_at, "isoformat") else str(o.created_at),
                "items": formatted_items,
                "products": formatted_items,
            })

        # Save to Redis with 1-hour TTL
        set_cache(cache_key, data, ttl=3600)

        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)


def _preload_order_item_lookups(order_items):
    """Bulk-fetches variant images, single sizes, variant colors, and ProductFilter colors."""
    from db.models import VariantImage, VariantSize, VariantValuePivot, ProductFilter

    variant_ids = list({it.variant_id for it in order_items if it.variant_id})
    product_ids = list({
        it.variant.product_id
        for it in order_items
        if it.variant and it.variant.product_id
    })

    images_map = {}
    sizes_by_variant = {}
    colors_map = {}
    filter_color_by_pid = {}

    if variant_ids:
        for img in VariantImage.objects.filter(variant_id__in=variant_ids).order_by("variant_id", "sort_order"):
            if img.variant_id not in images_map:
                images_map[img.variant_id] = img.image_url
        for sz in VariantSize.objects.filter(variant_id__in=variant_ids):
            sizes_by_variant.setdefault(sz.variant_id, []).append(sz.size_name)
        for piv in VariantValuePivot.objects.filter(variant_id__in=variant_ids).select_related("variable_value"):
            if piv.variant_id not in colors_map and piv.variable_value:
                colors_map[piv.variant_id] = piv.variable_value.label

    if product_ids:
        for pf in ProductFilter.objects.filter(product_id__in=product_ids).values("product_id", "color_family"):
            if pf.get("color_family"):
                filter_color_by_pid[pf["product_id"]] = pf["color_family"]

    return {
        "images_map": images_map,
        "sizes_by_variant": sizes_by_variant,
        "colors_map": colors_map,
        "filter_color_by_pid": filter_color_by_pid,
    }


def _format_customer_order_item(it, lookups):
    """Formats a single OrderItem with color fallback and canonical category/slug metadata."""
    v = it.variant
    prod = v.product if v else None
    img_url = lookups["images_map"].get(it.variant_id, "")

    selected_size = it.size_name or "Standard"
    if selected_size == "Standard" and it.variant_id:
        v_szs = lookups["sizes_by_variant"].get(it.variant_id, [])
        if len(v_szs) == 1:
            selected_size = v_szs[0]

    selected_color = getattr(it, "color", None) or "Default"
    if (selected_color == "Default" or not selected_color) and it.variant_id:
        selected_color = lookups["colors_map"].get(it.variant_id, "")
    if (not selected_color or selected_color == "Default") and prod:
        selected_color = lookups["filter_color_by_pid"].get(prod.id, "Default")
    if not selected_color:
        selected_color = "Default"

    cat_info = resolve_category_info(prod) if prod else {}
    title = prod.name if prod else "Product"
    qty = int(it.quantity or 1)
    price = float(it.price_at_purchase or 0.0)

    return {
        "id": it.id,
        "variantId": it.variant_id,
        "productId": prod.id if prod else 0,
        "slug": getattr(prod, "slug", None) if prod else None,
        "categorySlug": cat_info.get("categorySlug"),
        "rootCategorySlug": cat_info.get("rootCategorySlug"),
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
    }


def serialize_customer_order(order):
    """Serializes a single Order object with full items, timeline, shipment, refunds & address for Storefront."""
    items = list(OrderItem.objects.filter(order=order).select_related("variant__product"))
    lookups = _preload_order_item_lookups(items)
    formatted_items = [_format_customer_order_item(it, lookups) for it in items]

    addr_data = format_address(order.address)
    subtotal_val = sum(x["subtotal"] for x in formatted_items)
    total_val = float(order.total_amount or 0.0)
    shipping_fee_val, cod_fee_val = _extract_order_fees(order.shipment, total_val, subtotal_val)
    refunds_list = sanitize_customer_refunds(order.refunds)
    return {
        "id": str(order.id),
        "order_id": str(order.id),
        "orderNumber": f"#{order.id}",
        "userId": order.user_id,
        "addressId": order.address_id,
        "subtotal": subtotal_val,
        "shippingFee": shipping_fee_val,
        "codFee": cod_fee_val,
        "totalAmount": total_val,
        "total_amount": total_val,
        "paymentMethod": order.payment_method,
        "payment_method": order.payment_method,
        "paymentStatus": order.payment_status,
        "payment_status": order.payment_status,
        "orderStatus": order.order_status,
        "order_status": order.order_status,
        "razorpayOrderId": order.razorpay_order_id,
        "razorpayPaymentId": order.razorpay_payment_id,
        "timeline": sanitize_customer_timeline(order.timeline),
        "shipment": sanitize_customer_shipment(order.shipment),
        "refunds": refunds_list,
        "totalRefunded": round(sum(float(r.get("amount", 0) or 0) for r in refunds_list), 2),
        "address": addr_data,
        "shippingAddress": addr_data,
        "createdAt": order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at),
        "created_at": order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at),
        "items": formatted_items,
        "products": formatted_items,
    }


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def get(self, request, order_id):
        order = Order.objects.filter(id=order_id).select_related("address").first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        is_admin = getattr(request.user, "is_admin_flag", False)
        if not is_admin and str(order.user_id) != str(request.user.id):
            return Response({"success": False, "message": "Forbidden: Cannot access another user's order."}, status=status.HTTP_403_FORBIDDEN)

        return Response({"success": True, "data": serialize_customer_order(order)}, status=status.HTTP_200_OK)

class OrderCancelView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def post(self, request, order_id):
        order = Order.objects.filter(id=order_id).select_related("address").first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        is_admin = getattr(request.user, "is_admin_flag", False)
        if not is_admin and str(order.user_id) != str(request.user.id):
            return Response({"success": False, "message": "Forbidden: Cannot cancel another user's order."}, status=status.HTTP_403_FORBIDDEN)

        if order.order_status in ("Shipped", "Out for Delivery", "Delivered", "Cancelled", "Return Requested", "Refunded"):
            return Response({"success": False, "message": f"Order cannot be cancelled in status: {order.order_status}"}, status=status.HTTP_400_BAD_REQUEST)

        reason = str((request.data or {}).get("reason") or "").strip()
        msg = f"Order cancelled by customer: {reason}" if reason else "Order cancelled by customer"
        order.order_status = "Cancelled"
        timeline = list(order.timeline or [])
        timeline.append(build_timeline_entry("Cancelled", msg, actor="customer"))
        order.timeline = timeline
        order.save()

        # Restore inventory
        restock_order(order, actor="customer")
        invalidate_user_orders_cache(order.user_id)
        invalidate_dashboard_cache()

        return Response({
            "success": True,
            "message": "Order cancelled successfully.",
            "data": serialize_customer_order(order),
        }, status=status.HTTP_200_OK)

class OrderReturnView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def post(self, request, order_id):
        order = Order.objects.filter(id=order_id).select_related("address").first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        is_admin = getattr(request.user, "is_admin_flag", False)
        if not is_admin and str(order.user_id) != str(request.user.id):
            return Response({"success": False, "message": "Forbidden: Cannot return another user's order."}, status=status.HTTP_403_FORBIDDEN)

        if order.order_status != "Delivered":
            return Response({"success": False, "message": "Only delivered orders can be returned."}, status=status.HTTP_400_BAD_REQUEST)

        reason = str((request.data or {}).get("reason") or "").strip()
        msg = f"Return requested by customer: {reason}" if reason else "Customer requested return"
        order.order_status = "Return Requested"
        timeline = list(order.timeline or [])
        timeline.append(build_timeline_entry("Return Requested", msg, actor="customer"))
        order.timeline = timeline
        order.save()
        invalidate_user_orders_cache(order.user_id)
        invalidate_dashboard_cache()

        return Response({
            "success": True,
            "message": "Return request submitted successfully.",
            "data": serialize_customer_order(order),
        }, status=status.HTTP_200_OK)

