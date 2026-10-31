from datetime import datetime, timezone

ORDER_STATUSES = [
    "Pending", "Placed", "Shipped", "Out for Delivery",
    "Delivered", "Cancelled", "Refunded"
]

PAYMENT_STATUSES = ["Pending", "Paid", "Failed", "Refunded"]

TRANSITIONS = {
    "Pending": ["Placed", "Cancelled"],
    "Placed": ["Shipped", "Cancelled"],
    "Shipped": ["Out for Delivery", "Delivered", "Cancelled"],
    "Out for Delivery": ["Delivered", "Cancelled"],
    "Delivered": ["Refunded"],
    "Cancelled": [],
    "Refunded": [],
}

def normalize_payment_status(status_str: str) -> str:
    if not status_str:
        return "Pending"
    s = str(status_str).strip().lower()
    if s == "paid": return "Paid"
    if s == "failed": return "Failed"
    if s == "refunded": return "Refunded"
    return "Pending"

def format_payment_method(method: str) -> str:
    if not method: return "N/A"
    m = str(method).strip().lower()
    if m == "razorpay": return "Razorpay"
    if m == "cod": return "COD"
    return str(method)

def normalize_order_status(status_str: str) -> str:
    if not status_str: return "Pending"
    s = str(status_str).strip().lower()
    mapping = {
        "pending": "Pending",
        "placed": "Placed",
        "packed": "Placed",
        "processing": "Placed",
        "shipped": "Shipped",
        "out for delivery": "Out for Delivery",
        "delivered": "Delivered",
        "cancelled": "Cancelled",
        "refunded": "Refunded",
    }
    return mapping.get(s, "Pending")

def can_transition(from_status: str, to_status: str) -> bool:
    norm_from = normalize_order_status(from_status)
    norm_to = normalize_order_status(to_status)
    if norm_from == norm_to:
        return True
    return norm_to in TRANSITIONS.get(norm_from, [])

def build_timeline_entry(status_val: str, message: str, actor: str = "system"):
    return {
        "status": status_val,
        "message": message,
        "actor": actor,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

