from django.urls import re_path
from .views import AdminUploadImageView

urlpatterns = [
    re_path(r"^/?$", AdminUploadImageView.as_view()),
]

