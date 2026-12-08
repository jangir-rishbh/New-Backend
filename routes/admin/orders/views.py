import math
from datetime import datetime, timezone
from django.db.models import Count, Q, Sum
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from utils.delhivery_client import fetch_delhivery_waybill
from db.models import (
    Order, OrderItem
)
from config.product_cache import (
    invalidate_user_orders_cache,
    invalidate_dashboard_cache,
)
from routes.orders.order_helpers import (
    normalize_payment_status,
    normalize_order_status,
    is_valid_order_status,
    build_timeline_entry,
    can_transition,
    format_payment_method,
    restock_order,
)
from routes.orders.views import _preload_order_item_lookups, _format_customer_order_item

def to_admin_order_detail(order):
    if not order:
        return None

    items = list(OrderItem.objects.filter(order=order).select_related("variant__product"))
    lookups = _preload_order_item_lookups(items)
    products = []
    subtotal = 0.0

    for it in items:
        item_data = _format_customer_order_item(it, lookups)
        line_total = float(item_data["lineTotal"])
        subtotal += line_total

        products.append({
            "productId": item_data["productId"],
            "variantId": item_data["variantId"],
            "title": item_data["title"],
            "image": item_data["image"],
            "price": item_data["price"],
            "quantity": item_data["quantity"],
            "selectedSize": item_data["selectedSize"],
            "selectedColor": item_data["selectedColor"],
            "variantAttributes": {
                "Size": item_data["selectedSize"],
                "Colour": item_data["selectedColor"],
            },
            "lineTotal": line_total,
        })

    # Customer
    addr = order.address
    cust_name = (
        (order.user.full_name if order.user and order.user.full_name else None)
        or (addr.full_name if addr and addr.full_name else None)
        or "Guest"
    )
    customer = {
        "name": cust_name,
        "email": order.user.email if order.user else "N/A",
        "phone": (order.user.phone if (order.user and order.user.phone) else (addr.phone if addr else "N/A")) or "N/A",
    }

    # Shipping Address
    shipping_address = {
        "fullName": (addr.full_name if addr and addr.full_name else cust_name),
        "phone": (addr.phone if addr and addr.phone else customer["phone"]),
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
    total_refunded = round(sum(float(r.get("amount", 0) or 0) for r in refunds if isinstance(r, dict)), 2)
    total_amount = float(order.total_amount or 0.0)
    refundable_remaining = max(0.0, round(total_amount - total_refunded, 2))
    taxable_value = round(subtotal / 1.05, 2)
    gst_amount = round(subtotal - taxable_value, 2)

    # Timeline (Admin receives full audit info including isInternal markers)
    raw_timeline = list(order.timeline or [])
    timeline = []
    if raw_timeline:
        for idx, ev in enumerate(raw_timeline):
            if isinstance(ev, dict):
                ev_status = ev.get("status") or normalize_order_status(order.order_status)
                is_internal = bool(
                    ev.get("isInternal")
                    or ev.get("isPrivate")
                    or str(ev_status).strip().lower() in ("restocked", "internal note", "audit")
                )
                timeline.append({
                    "id": str(ev.get("id") or f"evt-{idx+1}"),
                    "type": ev.get("type", "status_change"),
                    "status": ev_status,
                    "message": ev.get("message") or ev.get("text") or "Order update",
                    "createdAt": ev.get("time") or ev.get("timestamp") or ev.get("createdAt") or (order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at)),
                    "actor": ev.get("actor", "System"),
                    "isInternal": is_internal,
                })
    else:
        timeline = [{
            "id": "initial-event",
            "type": "order_created",
            "status": normalize_order_status(order.order_status),
            "message": "Order placed by customer",
            "createdAt": order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at),
            "actor": "Customer",
            "isInternal": False,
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
    if "shippingFee" in shipment or "codFee" in shipment:
        shipping_fee = round(max(0.0, float(shipment.get("shippingFee") or 0.0)), 2)
        cod_fee = round(max(0.0, float(shipment.get("codFee") or 0.0)), 2)
    else:
        shipping_fee = round(max(0.0, total_amount - subtotal), 2)
        cod_fee = 0.0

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
        "codFee": cod_fee,
        "taxableValue": taxable_value,
        "gstAmount": gst_amount,
        "taxAmount": gst_amount,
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
        date_from = (request.query_params.get("dateFrom") or "").strip()
        date_to = (request.query_params.get("dateTo") or "").strip()

        try:
            page = max(1, int(request.query_params.get("page", 1)))
        except (TypeError, ValueError):
            page = 1
        try:
            lim_raw = str(request.query_params.get("limit") or "20").strip().lower()
            limit = 500 if lim_raw in ("all", "0") else max(1, min(500, int(lim_raw)))
        except (TypeError, ValueError):
            limit = 20

        base_qs = Order.objects.all().select_related("user", "address").order_by("-created_at")
        if payment_filter:
            base_qs = base_qs.filter(payment_status__iexact=payment_filter)
        if date_from:
            try:
                dt_from = datetime.strptime(date_from, "%Y-%m-%d").date()
                base_qs = base_qs.filter(created_at__date__gte=dt_from)
            except ValueError:
                pass
        if date_to:
            try:
                dt_to = datetime.strptime(date_to, "%Y-%m-%d").date()
                base_qs = base_qs.filter(created_at__date__lte=dt_to)
            except ValueError:
                pass
        if search:
            clean_search = search.lstrip("#").strip()
            matched_product_order_ids = OrderItem.objects.filter(
                variant__product__name__icontains=search
            ).values_list("order_id", flat=True)
            base_qs = base_qs.filter(
                Q(id__icontains=clean_search)
                | Q(user__full_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(user__phone__icontains=search)
                | Q(address__phone__icontains=search)
                | Q(address__full_name__icontains=search)
                | Q(shipment__trackingNumber__icontains=clean_search)
                | Q(id__in=matched_product_order_ids)
            )

        # Compute per-status chip counts across base_qs (before status chip filter)
        status_counts_raw = base_qs.values("order_status").annotate(cnt=Count("id"))
        status_counts = {"all": 0}
        for row in status_counts_raw:
            norm_st = normalize_order_status(row.get("order_status"))
            cnt = int(row.get("cnt") or 0)
            status_counts["all"] += cnt
            status_counts[norm_st] = status_counts.get(norm_st, 0) + cnt

        orders_qs = base_qs
        if status_filter:
            wanted_tokens = [s.strip() for s in status_filter.split(",") if s.strip()]
            if len(wanted_tokens) == 1:
                orders_qs = orders_qs.filter(order_status__iexact=wanted_tokens[0])
            elif wanted_tokens:
                q_st = Q()
                for tok in wanted_tokens:
                    q_st |= Q(order_status__iexact=tok)
                orders_qs = orders_qs.filter(q_st)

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

        # Accurate KPI aggregation (excluding Cancelled & Refunded from Net Revenue & Paid counts)
        active_qs = orders_qs.exclude(order_status__iregex=r"^(cancelled|refunded)$")
        agg = active_qs.aggregate(
            active_rev=Sum("total_amount"),
            paid_count=Count("id", filter=Q(payment_status__iexact="paid") | Q(payment_status__iexact="partially refunded")),
        )
        pending_count = orders_qs.filter(
            Q(order_status__iexact="pending")
            | Q(order_status__iexact="placed")
            | Q(order_status__iexact="confirmed")
        ).count()
        net_revenue = float(agg["active_rev"] or 0.0)
        for ref_list in active_qs.filter(payment_status__iexact="partially refunded").values_list("refunds", flat=True):
            if isinstance(ref_list, list):
                for r in ref_list:
                    if isinstance(r, dict):
                        net_revenue = max(0.0, net_revenue - float(r.get("amount", 0) or 0))
        net_revenue = round(net_revenue, 2)

        data = []
        for o in page_orders:
            products_count, line_items_count = counts_map.get(o.id, (0, 0))
            ship_dict = o.shipment if isinstance(o.shipment, dict) else {}
            cust_name = (
                (o.user.full_name if o.user and o.user.full_name else None)
                or (o.address.full_name if o.address and o.address.full_name else None)
                or "Guest"
            )
            data.append({
                "id": str(o.id),
                "orderNumber": f"#{str(o.id).upper()}",
                "userId": str(o.user_id) if o.user_id else "",
                "customerName": cust_name,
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
                "pending": int(pending_count or 0),
                "revenue": net_revenue,
                "statusCounts": status_counts,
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

        payload = request.data or {}
        new_status = str(payload.get("orderStatus") or payload.get("status") or "").strip()
        note = str(payload.get("note") or payload.get("reason") or "").strip()
        share_with_customer = bool(payload.get("shareNoteWithCustomer", False))

        if not new_status:
            return Response({"success": False, "message": "orderStatus is required."}, status=status.HTTP_400_BAD_REQUEST)
        if not is_valid_order_status(new_status):
            return Response({"success": False, "message": f"Invalid order status: {new_status}"}, status=status.HTTP_400_BAD_REQUEST)

        norm_from = normalize_order_status(order.order_status)
        norm_to = normalize_order_status(new_status)

        if norm_from == norm_to:
            # Idempotent update: do not spam duplicate timeline events when unchanged without a note
            if note and not share_with_customer:
                notes = list(order.notes or [])
                notes.append({
                    "id": f"note_{len(notes) + 1}",
                    "content": f"[{norm_to}] {note}",
                    "isPrivate": True,
                    "createdAt": datetime.now(timezone.utc).isoformat(),
                    "author": "Admin",
                })
                order.notes = notes
                order.save(update_fields=["notes"])
            return Response({
                "success": True,
                "message": f"Order is already {norm_to}.",
                "data": to_admin_order_detail(order)
            }, status=status.HTTP_200_OK)

        if not can_transition(norm_from, norm_to):
            return Response(
                {"success": False, "message": f"Cannot transition from {norm_from} to {norm_to}."},
                status=status.HTTP_400_BAD_REQUEST
            )

        order.order_status = norm_to
        timeline = list(order.timeline or [])
        cust_msg = (
            f"Status changed to {norm_to}: {note}"
            if (note and share_with_customer)
            else f"Order status changed to {norm_to}"
        )
        timeline.append(build_timeline_entry(norm_to, cust_msg, actor="admin"))
        order.timeline = timeline

        if note and not share_with_customer:
            notes = list(order.notes or [])
            notes.append({
                "id": f"note_{len(notes) + 1}",
                "content": f"[{norm_to}] {note}",
                "isPrivate": True,
                "createdAt": datetime.now(timezone.utc).isoformat(),
                "author": "Admin",
            })
            order.notes = notes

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
        if tracking_url:
            if not (tracking_url.startswith("http://") or tracking_url.startswith("https://")):
                return Response(
                    {"success": False, "message": "Tracking URL must start with http:// or https://."},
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


class AdminOrderFetchWaybillView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request, order_id):
        order = Order.objects.filter(id=order_id).first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        curr_norm = normalize_order_status(order.order_status)
        if curr_norm in ("Cancelled", "Refunded", "Return Requested"):
            return Response(
                {"success": False, "message": f"Cannot generate waybill for a {curr_norm} order."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        body = request.data or {}
        force = bool(body.get("force", False))
        ship = order.shipment if isinstance(order.shipment, dict) else {}
        existing_awb = str(ship.get("trackingNumber") or "").strip()
        if existing_awb and not force:
            return Response(
                {
                    "success": True,
                    "message": "Order already has an AWB number.",
                    "data": {
                        "waybill": existing_awb,
                        "carrier": str(ship.get("carrier") or "Delhivery"),
                        "trackingUrl": str(
                            ship.get("trackingUrl") or f"https://www.delhivery.com/track-v2/package/{existing_awb}"
                        ),
                        "alreadyExists": True,
                    },
                },
                status=status.HTTP_200_OK,
            )

        res = fetch_delhivery_waybill()
        if not res.get("ok") or not res.get("waybill"):
            return Response(
                {"success": False, "message": res.get("message") or "Unable to fetch Delhivery waybill."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        awb = res["waybill"]
        return Response(
            {
                "success": True,
                "message": "Delhivery WayBill fetched successfully.",
                "data": {
                    "waybill": awb,
                    "carrier": "Delhivery",
                    "trackingUrl": res["trackingUrl"],
                    "alreadyExists": False,
                },
            },
            status=status.HTTP_200_OK,
        )

class AdminOrderCodView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request, order_id):
        order = Order.objects.filter(id=order_id).first()
        if not order:
            return Response({"success": False, "message": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        if normalize_order_status(order.order_status) in ("Cancelled", "Refunded"):
            return Response(
                {"success": False, "message": f"Cannot collect COD payment on a {order.order_status} order."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if format_payment_method(order.payment_method).upper() != "COD":
            return Response(
                {"success": False, "message": "Only Cash on Delivery orders can be marked as COD Paid."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if normalize_payment_status(order.payment_status) == "Paid":
            return Response(
                {"success": False, "message": "Order payment is already marked Paid."},
                status=status.HTTP_400_BAD_REQUEST,
            )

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

        norm_pay = normalize_payment_status(order.payment_status)
        if norm_pay not in ("Paid", "Partially Refunded"):
            return Response(
                {"success": False, "message": f"Cannot record refund when payment status is {norm_pay}."},
                status=status.HTTP_400_BAD_REQUEST,
            )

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
        share_reason = bool(refund_data.get("shareReasonWithCustomer", False))
        restock_items = bool(refund_data.get("restockItems", False))

        refunds.append({
            "id": f"ref_{len(refunds) + 1}",
            "amount": amt,
            "reason": reason,
            "isReasonInternal": not share_reason,
            "status": "Success",
            "createdAt": datetime.now(timezone.utc).isoformat(),
        })
        new_total_refunded = round(total_refunded + amt, 2)
        is_full_refund = new_total_refunded >= (total_amount - 0.01)

        order.refunds = refunds
        order.payment_status = "Refunded" if is_full_refund else "Partially Refunded"
        if is_full_refund:
            order.order_status = "Refunded"

        if not share_reason:
            notes = list(order.notes or [])
            notes.append({
                "id": f"note_{len(notes) + 1}",
                "content": f"[Refund ₹{amt:.0f}] {reason}",
                "isPrivate": True,
                "createdAt": datetime.now(timezone.utc).isoformat(),
                "author": "Admin",
            })
            order.notes = notes

        timeline = list(order.timeline or [])
        tl_msg = f"Refund processed: ₹{amt:.0f} ({reason})" if share_reason else f"Refund processed: ₹{amt:.0f}"
        timeline.append(build_timeline_entry("Refunded", tl_msg, actor="admin"))
        order.timeline = timeline
        order.save()

        if restock_items:
            restock_order(order, actor="admin")

        invalidate_user_orders_cache(order.user_id)
        invalidate_dashboard_cache()

        return Response({
            "success": True,
            "message": "Refund recorded.",
            "data": to_admin_order_detail(order)
        }, status=status.HTTP_200_OK)

