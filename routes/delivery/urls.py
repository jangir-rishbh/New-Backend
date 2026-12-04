from django.urls import re_path
from .views import DeliveryCheckView, PublicDeliveryConfigView

urlpatterns = [
    re_path(r"^check/?$", DeliveryCheckView.as_view()),
    re_path(r"^config/?$", PublicDeliveryConfigView.as_view()),
]
