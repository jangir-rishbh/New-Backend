from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Sum
from middlewares.require_admin import IsAdminUserStrict
from db.models import Product, Order, Variable, Profile

class AdminDashboardSummaryView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        try:
            # 1. High-speed aggregate counts directly in DB
            product_count = Product.objects.count()
            order_count = Order.objects.count()
            total_rev_dict = Order.objects.filter(payment_status__iexact="paid").aggregate(total=Sum("total_amount"))
            total_revenue = float(total_rev_dict["total"] or 0)
            variable_count = Variable.objects.count()
            user_count = Profile.objects.count()

            # 2. Latest 6 orders with pre-fetched relations
            latest_orders = Order.objects.select_related("user", "address").order_by("-id")[:6]
            orders_data = []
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

            return Response({
                "success": True,
                "data": {
                    "productCount": product_count,
                    "orderCount": order_count,
                    "totalRevenue": total_revenue,
                    "variableCount": variable_count,
                    "userCount": user_count,
                    "recentOrders": orders_data,
                }
            }, status=status.HTTP_200_OK)
        except Exception as err:
            return Response({"success": False, "message": str(err)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
