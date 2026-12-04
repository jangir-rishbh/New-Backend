from datetime import datetime, timezone

ORDER_STATUSES = [
    "Pending", "Placed", "Confirmed", "Shipped", "Out for Delivery",
    "Delivered", "Cancelled", "Return Requested", "Refunded"
]

PAYMENT_STATUSES = ["Pending", "Paid", "Failed", "Partially Refunded", "Refunded"]

TRANSITIONS = {
    "Pending": ["Placed", "Confirmed", "Shipped", "Cancelled"],
    "Placed": ["Confirmed", "Shipped", "Cancelled"],
    "Confirmed": ["Shipped", "Cancelled"],
    "Shipped": ["Out for Delivery", "Delivered", "Cancelled"],
    "Out for Delivery": ["Delivered", "Cancelled"],
    "Delivered": ["Return Requested", "Refunded"],
    "Return Requested": ["Refunded", "Delivered"],
    "Cancelled": ["Refunded"],
    "Refunded": [],
}

def normalize_payment_status(status_str: str) -> str:
    if not status_str:
        return "Pending"
    s = str(status_str).strip().lower()
    if s == "paid": return "Paid"
    if s == "failed": return "Failed"
    if s in ("partially refunded", "partially_refunded"): return "Partially Refunded"
    if s == "refunded": return "Refunded"
    return "Pending"

def format_payment_method(method: str) -> str:
    if not method: return "N/A"
    m = str(method).strip().lower()
    if m == "razorpay": return "Razorpay"
    if m == "cod": return "COD"
    return str(method)

ORDER_STATUS_MAPPING = {
    "pending": "Pending",
    "placed": "Placed",
    "packed": "Confirmed",
    "processing": "Confirmed",
    "confirmed": "Confirmed",
    "shipped": "Shipped",
    "dispatched": "Shipped",
    "out for delivery": "Out for Delivery",
    "out_for_delivery": "Out for Delivery",
    "delivered": "Delivered",
    "cancelled": "Cancelled",
    "return requested": "Return Requested",
    "return_requested": "Return Requested",
    "returned": "Return Requested",
    "refunded": "Refunded",
}

def is_valid_order_status(status_str: str) -> bool:
    if not status_str:
        return False
    return str(status_str).strip().lower() in ORDER_STATUS_MAPPING

def normalize_order_status(status_str: str) -> str:
    if not status_str: return "Pending"
    s = str(status_str).strip().lower()
    return ORDER_STATUS_MAPPING.get(s, "Pending")

def can_transition(from_status: str, to_status: str) -> bool:
    norm_from = normalize_order_status(from_status)
    norm_to = normalize_order_status(to_status)
    if norm_from == norm_to:
        return True
    return norm_to in TRANSITIONS.get(norm_from, [])

def build_timeline_entry(status_val: str, message: str, actor: str = "system", is_internal: bool = False):
    return {
        "status": status_val,
        "message": message,
        "actor": actor,
        "isInternal": bool(is_internal),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def restock_order(order, actor: str = "system") -> bool:
    """
    Restocks items for a cancelled order (VariantSize, ProductVariant, ProductInventory).
    Idempotent: prevents double restocking.
    """
    from db.models import OrderItem, ProductVariant, VariantSize, ProductInventory
    from django.db.models import F
    from config.product_cache import invalidate_product_cache, invalidate_catalog_cache

    shipment = dict(order.shipment or {})
    if shipment.get("is_restocked"):
        return False  # Already restocked

    # Gather items snapshot from notes or fallback to OrderItem rows
    notes = list(order.notes or [])
    snapshot_items = None
    for n in notes:
        if isinstance(n, dict) and n.get("type") == "order_items_snapshot":
            snapshot_items = n.get("items")
            break

    affected_product_ids = set()

    if snapshot_items:
        for it in snapshot_items:
            var_id = it.get("variant_id")
            qty = int(it.get("quantity") or 1)
            size_name = it.get("size")
            prod_id = it.get("product_id")

            if var_id:
                # 1. VariantSize stock
                if size_name:
                    vs = VariantSize.objects.filter(variant_id=var_id, size_name__iexact=str(size_name).strip()).first()
                    if vs:
                        vs.stock = (vs.stock or 0) + qty
                        vs.save(update_fields=["stock"])

                # 2. ProductVariant stock
                pv = ProductVariant.objects.filter(id=var_id).first()
                if pv:
                    pv.stock = (pv.stock or 0) + qty
                    pv.save(update_fields=["stock"])
                    if not prod_id:
                        prod_id = pv.product_id

            if prod_id:
                affected_product_ids.add(prod_id)
                ProductInventory.objects.filter(product_id=prod_id).update(stock_quantity=F("stock_quantity") + qty)
    else:
        # Fallback to OrderItem rows
        items = OrderItem.objects.filter(order=order).select_related("variant")
        for it in items:
            v = it.variant
            qty = int(it.quantity or 1)
            size_name = it.size_name
            if v:
                v.stock = (v.stock or 0) + qty
                v.save(update_fields=["stock"])
                if size_name:
                    vs = VariantSize.objects.filter(variant_id=v.id, size_name__iexact=str(size_name).strip()).first()
                    if vs:
                        vs.stock = (vs.stock or 0) + qty
                        vs.save(update_fields=["stock"])
                else:
                    vs = VariantSize.objects.filter(variant_id=v.id).first()
                    if vs:
                        vs.stock = (vs.stock or 0) + qty
                        vs.save(update_fields=["stock"])
                if v.product_id:
                    affected_product_ids.add(v.product_id)
                    ProductInventory.objects.filter(product_id=v.product_id).update(stock_quantity=F("stock_quantity") + qty)

    # Invalidate caches
    for pid in affected_product_ids:
        try:
            invalidate_product_cache(pid)
        except Exception:
            pass
    try:
        invalidate_catalog_cache()
    except Exception:
        pass

    shipment["is_restocked"] = True
    order.shipment = shipment
    timeline = list(order.timeline or [])
    timeline.append(build_timeline_entry("Restocked", f"Stock restored to inventory ({actor})", actor=actor, is_internal=True))
    order.timeline = timeline
    order.save(update_fields=["shipment", "timeline"])
    return True


