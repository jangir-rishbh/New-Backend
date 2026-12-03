import math
from datetime import datetime, timezone
from django.db.models import Count, Q, Sum
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import (
    Order, OrderItem, VariantImage, VariantSize, VariantValuePivot
)
from config.product_cache import (
    invalidate_user_orders_cache,
    invalidate_dashboard_cache,
)
from routes.orders.order_helpers import (
    normalize_payment_status,
    normalize_order_status,
    build_timeline_entry,
    can_transition,
    format_payment_method,
    restock_order,
)

def to_admin_order_detail(order):
    if not order:
        return None

    items = OrderItem.objects.filter(order=order).select_related("variant__product")
    products = []
    subtotal = 0.0

    for it in items:
        v = it.variant
        prod = v.product if v else None

        # Images
        img_url = ""
        if v:
            img = VariantImage.objects.filter(variant_id=v.id).order_by("sort_order").first()
            if img:
                img_url = img.image_url

        # Size
        selected_size = it.size_name or "Standard"
        if selected_size == "Standard" and v:
            v_szs = list(VariantSize.objects.filter(variant_id=v.id).values_list("size_name", flat=True))
            if len(v_szs) == 1:
                selected_size = v_szs[0]

        # Color
        selected_color = "Default"
        if v:
            piv = VariantValuePivot.objects.filter(variant_id=v.id).select_related("variable_value").first()
            if piv and piv.variable_value:
                selected_color = piv.variable_value.label

        qty = int(it.quantity or 1)
        price = float(it.price_at_purchase or 0.0)
        line_total = price * qty
        subtotal += line_total

        products.append({
            "productId": prod.id if prod else 0,
            "variantId": it.variant_id,
            "title": prod.name if prod else "Product",
            "image": img_url,
            "price": price,
            "quantity": qty,
            "selectedSize": selected_size,
            "selectedColor": selected_color,
            "variantAttributes": {
                "Size": selected_size,
                "Colour": selected_color
            },
            "lineTotal": line_total,
        })

    # Customer
    customer = {
        "name": order.user.full_name if order.user else "Guest",
        "email": order.user.email if order.user else "N/A",
        "phone": order.user.phone if (order.user and order.user.phone) else (order.address.phone if order.address else "N/A"),
    }

    # Shipping Address
    addr = order.address
    shipping_address = {
        "fullName": addr.full_name if addr else (order.user.full_name if order.user else "Customer"),
        "phone": addr.phone if addr else (order.user.phone if order.user else "N/A"),
        "address_line1": addr.address_line1 if (addr and addr.address_line1) else (addr.house_no if addr else ""),
        "address_line2": addr.road_area if (addr and addr.road_area) else "",
        "city": addr.city if addr else "",
        "state": addr.state if addr else "",
        "pincode": addr.pincode if addr else "",
        "country": "India",
        "addressType": addr.address_type if (addr and addr.address_type) else "home",
    }

    # Payment
    payment = {
        "method": format_payment_method(order.payment_method),
        "status": normalize_payment_status(order.payment_status),
        "razorpayOrderId": order.razorpay_order_id,
        "razorpayPaymentId": getattr(order, "razorpay_payment_id", None),
    }

    # Refunds & Financials
    refunds = list(order.refunds or [])
    total_refunded = sum(float(r.get("amount", 0)) for r in refunds if isinstance(r, dict))
    total_amount = float(order.total_amount or 0.0)
    refundable_remaining = max(0.0, total_amount - total_refunded)

    # Timeline
    raw_timeline = list(order.timeline or [])
    timeline = []
    if raw_timeline:
        for idx, ev in enumerate(raw_timeline):
            if isinstance(ev, dict):
                timeline.append({
                    "id": str(ev.get("id") or f"evt-{idx+1}"),
                    "type": ev.get("type", "status_change"),
                    "status": ev.get("status") or normalize_order_status(order.order_status),
                    "message": ev.get("message") or ev.get("text") or "Order update",
                    "createdAt": ev.get("time") or ev.get("timestamp") or ev.get("createdAt") or (order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at)),
                    "actor": ev.get("actor", "System"),
                })
    else:
        timeline = [{
            "id": "initial-event",
            "type": "order_created",
            "status": normalize_order_status(order.order_status),
            "message": "Order placed by customer",
            "createdAt": order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at),
            "actor": "Customer",
        }]

    # Notes (exclude internal system snapshots like order_items_snapshot and empty notes)
    raw_notes = list(order.notes or [])
    notes = []
    for idx, n in enumerate(raw_notes):
        if isinstance(n, dict):
            if n.get("type") == "order_items_snapshot":
                continue
            content_str = str(n.get("content") or n.get("text") or n.get("message") or "").strip()
            if not content_str:
                continue
            notes.append({
                "id": str(n.get("id") or f"note-{idx+1}"),
                "content": content_str,
                "isPrivate": n.get("isPrivate", True),
                "createdAt": n.get("createdAt") or n.get("timestamp") or (order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at)),
                "author": n.get("author", "Admin"),
            })
        elif isinstance(n, str) and n.strip():
            notes.append({
                "id": f"note-{idx+1}",
                "content": n.strip(),
                "isPrivate": True,
                "createdAt": order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at),
                "author": "Admin",
            })

    # Shipment
    shipment = order.shipment if (order.shipment and isinstance(order.shipment, dict)) else {}
    shipping_fee = round(max(0.0, total_amount - subtotal), 2)

    return {
        "id": str(order.id),
        "orderNumber": f"#{str(order.id).upper()}",
        "userId": str(order.user_id) if order.user_id else "",
        "customer": customer,
        "shippingAddress": shipping_address,
        "products": products,
        "items": products,  # alias for backwards compatibility
        "payment": payment,
        "paymentMethod": format_payment_method(order.payment_method),
        "paymentStatus": normalize_payment_status(order.payment_status),
        "subtotal": subtotal,
        "discount": 0.0,
        "shippingFee": shipping_fee,
        "taxAmount": 0.0,
        "totalAmount": total_amount,
        "orderStatus": normalize_order_status(order.order_status),
        "notes": notes,
        "timeline": timeline,
        "shipment": shipment,
        "refunds": refunds,
        "totalRefunded": total_refunded,
        "refundableRemaining": refundable_remaining,
        "createdAt": order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at),
    }

class AdminOrderListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        status_filter = (request.query_params.get("status") or "").strip()
        payment_filter = (request.query_params.get("payment") or "").strip()
        search = (request.query_params.get("search") or "").strip()

        try:
            page = max(1, int(request.query_params.get("page", 1)))
        except (TypeError, ValueError):
            page = 1
        try:
            lim_raw = str(request.query_params.get("limit") or "20").strip().lower()
            limit = 200 if lim_raw in ("all", "0") else max(1, min(200, int(lim_raw)))
        except (TypeError, ValueError):
            limit = 20

        orders_qs = Order.objects.all().select_related("user", "address").order_by("-created_at")
        if status_filter:
            orders_qs = orders_qs.filter(order_status__iexact=status_filter)
        if payment_filter:
            orders_qs = orders_qs.filter(payment_status__iexact=payment_filter)
        if search:
            clean_search = search.lstrip("#").strip()
            orders_qs = orders_qs.filter(
                Q(id__icontains=clean_search)
                | Q(user__full_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(user__phone__icontains=search)
                | Q(address__phone__icontains=search)
            )

        total = orders_qs.count()
        start = (page - 1) * limit
        page_orders = list(orders_qs[start : start + limit])
        order_ids = [o.id for o in page_orders]

        # Single bulk query for item & quantity counts (eliminates N+1 queries)
        counts_map = {}
        if order_ids:
            for row in (
                OrderItem.objects.filter(order_id__in=order_ids)
                .values("order_id")
                .annotate(products_count=Count("id"), line_items_count=Sum("quantity"))
            ):
                counts_map[row["order_id"]] = (
                    int(row["products_count"] or 0),
                    int(row["line_items_count"] or 0),
                )

        # Single DB aggregation for summary KPIs across filtered orders
        agg = orders_qs.aggregate(
            total_rev=Sum("total_amount"),
            paid_count=Count("id", filter=Q(payment_status__iexact="paid")),
            pending_count=Count(
                "id",
                filter=Q(order_status__iexact="pending")
                | Q(order_status__iexact="placed")
                | Q(order_status__iexact="confirmed"),
            ),
        )

        data = []
        for o in page_orders:
            products_count, line_items_count = counts_map.get(o.id, (0, 0))
            ship_dict = o.shipment if isinstance(o.shipment, dict) else {}
            data.append({
                "id": str(o.id),
                "orderNumber": f"#{str(o.id).upper()}",
                "userId": str(o.user_id) if o.user_id else "",
                "customerName": o.user.full_name if o.user else "Guest",
                "customerEmail": o.user.email if o.user else "N/A",
                "customerPhone": (o.user.phone if o.user and o.user.phone else (o.address.phone if o.address else "")),
                "productsCount": products_count,
                "lineItemsCount": line_items_count,
                "totalAmount": float(o.total_amount or 0.0),
                "paymentStatus": normalize_payment_status(o.payment_status),
                "paymentMethod": format_payment_method(o.payment_method),
                "orderStatus": normalize_order_status(o.order_status),
                "trackingNumber": ship_dict.get("trackingNumber") or "",
                "carrier": ship_dict.get("carrier") or "",
                "createdAt": o.created_at.isoformat() if hasattr(o.created_at, "isoformat") else str(o.created_at),
            })

        return Response({
            "success": True,
            "data": data,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": math.ceil(total / limit) if limit else 1,
            },
            "summary": {
                "total": total,
                "paid": int(agg["paid_count"] or 0),
                "pending": int(agg["pending_count"] or 0),
                "revenue": float(agg["total_rev"] or 0.0),
            },
        }, status=status.HTTP_200_OK)

class AdminOrderDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request, order_id):
        order = Order.objects.filter(id=order_id).select_related("user", "address").first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        data = to_admin_order_detail(order)
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

class AdminOrderStatusView(APIView):
    permission_classes = [IsAdminUserStrict]

    def patch(self, request, order_id):
        order = Order.objects.filter(id=order_id).first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        new_status = (request.data or {}).get("orderStatus") or (request.data or {}).get("status")
        note = str((request.data or {}).get("note") or (request.data or {}).get("reason") or "").strip()
        if not new_status or not can_transition(order.order_status, new_status):
            return Response(
                {"success": False, "message": f"Cannot transition from {order.order_status} to {new_status}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        order.order_status = normalize_order_status(new_status)
        timeline = list(order.timeline or [])
        msg = f"Status changed to {order.order_status}: {note}" if note else f"Order status changed to {order.order_status}"
        timeline.append(build_timeline_entry(order.order_status, msg, actor="admin"))
        order.timeline = timeline
        order.save()

        if order.order_status == "Cancelled":
            restock_order(order, actor="admin")

        invalidate_user_orders_cache(order.user_id)
        invalidate_dashboard_cache()

        return Response({
            "success": True,
            "message": "Order status updated.",
            "data": to_admin_order_detail(order)
        }, status=status.HTTP_200_OK)

class AdminOrderPaymentStatusView(APIView):
    permission_classes = [IsAdminUserStrict]

    def patch(self, request, order_id):
        order = Order.objects.filter(id=order_id).first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        new_status = normalize_payment_status((request.data or {}).get("paymentStatus"))
        order.payment_status = new_status
        order.save()
        invalidate_user_orders_cache(order.user_id)
        invalidate_dashboard_cache()
        return Response({
            "success": True,
            "message": "Payment status updated.",
            "data": to_admin_order_detail(order)
        }, status=status.HTTP_200_OK)

class AdminOrderNotesView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request, order_id):
        order = Order.objects.filter(id=order_id).first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        note_text = str((request.data or {}).get("content") or (request.data or {}).get("note") or "").strip()
        if not note_text:
            return Response({"success": False, "message": "Note content is required."}, status=status.HTTP_400_BAD_REQUEST)
        is_private = (request.data or {}).get("isPrivate", True)
        notes = list(order.notes or [])
        notes.append({
            "id": f"note_{len(notes) + 1}",
            "content": note_text,
            "isPrivate": is_private,
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "author": "Admin",
        })
        order.notes = notes
        order.save()
        return Response({
            "success": True,
            "message": "Note added.",
            "data": to_admin_order_detail(order)
        }, status=status.HTTP_200_OK)

class AdminOrderShipmentView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request, order_id):
        order = Order.objects.filter(id=order_id).first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        curr_norm = normalize_order_status(order.order_status)
        if curr_norm in ("Cancelled", "Refunded", "Return Requested"):
            return Response(
                {"success": False, "message": f"Cannot dispatch or update shipment on a {curr_norm} order."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        ship_data = request.data or {}
        tracking_num = str(ship_data.get("trackingNumber") or "").strip()
        carrier = str(ship_data.get("carrier") or "Courier").strip() or "Courier"
        tracking_url = str(ship_data.get("trackingUrl") or "").strip()
        est_delivery = str(ship_data.get("estimatedDelivery") or "").strip()
        dispatch_note = str(ship_data.get("dispatchNote") or "").strip()

        if not tracking_num:
            return Response(
                {"success": False, "message": "Tracking / AWB number is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        merged_shipment = dict(order.shipment or {}) if isinstance(order.shipment, dict) else {}
        is_update = bool(merged_shipment.get("trackingNumber"))
        merged_shipment.update({
            "carrier": carrier,
            "trackingNumber": tracking_num,
            "trackingUrl": tracking_url or None,
            "estimatedDelivery": est_delivery or None,
            "dispatchNote": dispatch_note or None,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        })
        order.shipment = merged_shipment

        timeline = list(order.timeline or [])
        msg = (
            f"Tracking updated ({carrier}: {tracking_num})"
            if is_update
            else f"Dispatched via {carrier} (AWB: {tracking_num})"
        )
        if est_delivery:
            msg = f"{msg} • Est. delivery {est_delivery}"
        timeline.append(build_timeline_entry("Shipped", msg, actor="admin"))
        order.timeline = timeline

        if curr_norm in ("Pending", "Placed", "Confirmed"):
            order.order_status = "Shipped"
        order.save()

        invalidate_user_orders_cache(order.user_id)
        invalidate_dashboard_cache()

        return Response({
            "success": True,
            "message": "Shipment updated successfully.",
            "data": to_admin_order_detail(order)
        }, status=status.HTTP_200_OK)

class AdminOrderCodView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request, order_id):
        order = Order.objects.filter(id=order_id).first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        order.payment_status = "Paid"
        timeline = list(order.timeline or [])
        timeline.append(build_timeline_entry("COD Paid", "Cash on Delivery payment collected", actor="admin"))
        order.timeline = timeline
        order.save()
        invalidate_user_orders_cache(order.user_id)
        invalidate_dashboard_cache()
        return Response({
            "success": True,
            "message": "COD marked as Paid.",
            "data": to_admin_order_detail(order)
        }, status=status.HTTP_200_OK)

class AdminOrderRefundView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request, order_id):
        order = Order.objects.filter(id=order_id).first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        refund_data = request.data or {}
        try:
            amt = round(float(refund_data.get("amount") or 0.0), 2)
        except (TypeError, ValueError):
            amt = 0.0

        refunds = list(order.refunds or [])
        total_refunded = sum(float(r.get("amount", 0)) for r in refunds if isinstance(r, dict))
        total_amount = float(order.total_amount or 0.0)
        refundable_remaining = max(0.0, round(total_amount - total_refunded, 2))

        if amt <= 0:
            return Response({"success": False, "message": "Refund amount must be greater than ₹0."}, status=status.HTTP_400_BAD_REQUEST)
        if amt > refundable_remaining + 0.01:
            return Response(
                {"success": False, "message": f"Refund amount (₹{amt}) exceeds remaining refundable balance (₹{refundable_remaining})."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        reason = str(refund_data.get("reason") or "Admin requested refund").strip()
        refunds.append({
            "id": f"ref_{len(refunds) + 1}",
            "amount": amt,
            "reason": reason,
            "status": "Success",
            "createdAt": datetime.now(timezone.utc).isoformat(),
        })
        new_total_refunded = round(total_refunded + amt, 2)
        is_full_refund = new_total_refunded >= (total_amount - 0.01)

        order.refunds = refunds
        order.payment_status = "Refunded" if is_full_refund else "Partially Refunded"
        if is_full_refund:
            order.order_status = "Refunded"

        timeline = list(order.timeline or [])
        timeline.append(build_timeline_entry("Refunded", f"Refund processed: ₹{amt:.0f} ({reason})", actor="admin"))
        order.timeline = timeline
        order.save()

        invalidate_user_orders_cache(order.user_id)
        invalidate_dashboard_cache()

        return Response({
            "success": True,
            "message": "Refund recorded.",
            "data": to_admin_order_detail(order)
        }, status=status.HTTP_200_OK)

