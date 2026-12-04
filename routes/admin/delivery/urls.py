from django.urls import re_path
from .views import (
    AdminDeliverySettingsView,
    AdminDeliveryZoneListCreateView,
    AdminDeliveryZoneDetailView,
    AdminDeliveryTestView,
    AdminDeliverySyncProductsView,
)

urlpatterns = [
    re_path(r"^settings/?$", AdminDeliverySettingsView.as_view()),
    re_path(r"^zones/?$", AdminDeliveryZoneListCreateView.as_view()),
    re_path(r"^zones/(?P<zone_id>[^/]+)/?$", AdminDeliveryZoneDetailView.as_view()),
    re_path(r"^test/?$", AdminDeliveryTestView.as_view()),
    re_path(r"^sync-products-standard/?$", AdminDeliverySyncProductsView.as_view()),
]
