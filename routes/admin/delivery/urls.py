from django.urls import re_path
from .views import AdminDeliverySettingsView

urlpatterns = [
    re_path(r"^settings/?$", AdminDeliverySettingsView.as_view()),
]
