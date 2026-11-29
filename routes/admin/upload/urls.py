from django.urls import re_path
from .views import AdminUploadImageView, AdminUploadSignatureView

urlpatterns = [
    re_path(r"^signature/?$", AdminUploadSignatureView.as_view()),
    re_path(r"^/?$", AdminUploadImageView.as_view()),
]


