from django.urls import re_path, include
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from .dashboard import AdminDashboardSummaryView

class AdminRootView(APIView):
    permission_classes = [IsAdminUserStrict]
    def get(self, request):
        return Response({"success": True, "message": "Admin API"}, status=status.HTTP_200_OK)

urlpatterns = [
    re_path(r"^$", AdminRootView.as_view()),
    re_path(r"^dashboard/summary/?$", AdminDashboardSummaryView.as_view()),
    re_path(r"^cache/", include("routes.admin.cache.urls")),
    re_path(r"^upload/?", include("routes.admin.upload.urls")),
    re_path(r"^products/?", include("routes.admin.products.urls")),
    re_path(r"^categories/?", include("routes.admin.categories.urls")),
    re_path(r"^brands/?", include("routes.admin.brands.urls")),
    re_path(r"^variables/?", include("routes.admin.variables.urls")),
    re_path(r"^attributes/?", include("routes.admin.attributes.urls")),
    re_path(r"^orders/?", include("routes.admin.orders.urls")),
    re_path(r"^delivery/?", include("routes.admin.delivery.urls")),
    re_path(r"^inventory/?", include("routes.admin.inventory.urls")),
    re_path(r"^users/?", include("routes.admin.users.urls")),
]
