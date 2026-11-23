from django.urls import re_path
from .views import AdminInventoryListView, AdminInventoryUpdateView

urlpatterns = [
    re_path(r"^$", AdminInventoryListView.as_view(), name="admin_inventory_list"),
    re_path(r"^update/?$", AdminInventoryUpdateView.as_view(), name="admin_inventory_update"),
]
