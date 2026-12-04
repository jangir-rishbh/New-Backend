import os
import time
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import connection
from middlewares.require_admin import IsAdminUserStrict
from db.models import Order
from config.product_cache import get_cache, set_cache

ENV_PREFIX = os.getenv("DB_MODE", "local").strip().lower()
DASHBOARD_CACHE_KEY = f"{ENV_PREFIX}:admin:dashboard:summary"

class AdminDashboardSummaryView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        start_time = time.time()
        try:
            # 1. Try Redis cache first (sub-3ms instant response)
            params = getattr(request, "query_params", request.GET)
            force_refresh = (params.get("refresh") or "").strip().lower() in ("true", "1")
            if not force_refresh:
                cached = get_cache(DASHBOARD_CACHE_KEY)
                if cached:
                    cached["cached"] = True
                    cached["responseTimeMs"] = round((time.time() - start_time) * 1000, 2)
                    return Response(cached, status=status.HTTP_200_OK)

            # 2. Consolidated single-trip SQL aggregation
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        (SELECT COUNT(*) FROM products) AS product_count,
                        (SELECT COUNT(*) FROM orders) AS order_count,
                        (SELECT COALESCE(SUM(total_amount), 0) FROM orders WHERE LOWER(payment_status) IN ('paid', 'partially refunded') AND LOWER(COALESCE(order_status, '')) NOT IN ('cancelled', 'refunded')) AS gross_paid_revenue,
                        (SELECT COUNT(*) FROM variables) AS variable_count,
                        (SELECT COUNT(*) FROM profiles) AS user_count,
                        (SELECT COUNT(*) FROM product_inventory WHERE stock_quantity <= 5) AS low_stock_count;
                """)
                row = cursor.fetchone()
                product_count = int(row[0] or 0)
                order_count = int(row[1] or 0)
                total_revenue = float(row[2] or 0)
                variable_count = int(row[3] or 0)
                user_count = int(row[4] or 0)
                low_stock_count = int(row[5] or 0)

            # Subtract partial refunds on active partially-refunded orders so net revenue stays exact
            partial_refunds = Order.objects.filter(
                payment_status__iexact="Partially Refunded"
            ).exclude(
                order_status__iregex=r"^(cancelled|refunded)$"
            ).values_list("refunds", flat=True)
            for ref_list in partial_refunds:
                if isinstance(ref_list, list):
                    for r in ref_list:
                        if isinstance(r, dict):
                            total_revenue = max(0.0, total_revenue - float(r.get("amount", 0) or 0))
            total_revenue = round(total_revenue, 2)

            # 3. Latest 6 orders with pre-fetched relations
            orders_data = []
            if order_count > 0:
                latest_orders = Order.objects.select_related("user", "address").order_by("-id")[:6]
                for o in latest_orders:
                    cust_name = (o.address.full_name if o.address else None) or (o.user.full_name if o.user else "Customer")
                    orders_data.append({
                        "id": str(o.id),
                        "orderNumber": f"ORD-{o.id}",
                        "customerName": cust_name,
                        "totalAmount": float(o.total_amount or 0),
                        "orderStatus": o.order_status or "placed",
                        "createdAt": o.created_at.isoformat() if hasattr(o.created_at, "isoformat") else str(o.created_at),
                    })

            resp_payload = {
                "success": True,
                "data": {
                    "productCount": product_count,
                    "orderCount": order_count,
                    "totalRevenue": total_revenue,
                    "variableCount": variable_count,
                    "userCount": user_count,
                    "lowStockCount": low_stock_count,
                    "recentOrders": orders_data,
                },
                "cached": False,
                "responseTimeMs": round((time.time() - start_time) * 1000, 2),
            }

            # Cache in Redis with configurable TTL
            dash_ttl = 60
            try:
                from config.product_cache import get_cache_settings
                dash_ttl = get_cache_settings().get("adminDashboardSummary", 60)
            except Exception:
                pass
            set_cache(DASHBOARD_CACHE_KEY, resp_payload, ttl=dash_ttl)

            return Response(resp_payload, status=status.HTTP_200_OK)
        except Exception as err:
            return Response({"success": False, "message": str(err)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
