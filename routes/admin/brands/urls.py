from django.urls import re_path
from .views import AdminBrandListView, AdminBrandDetailView

urlpatterns = [
    re_path(r"^(?P<pk>\d+)/?$", AdminBrandDetailView.as_view()),
    re_path(r"^/?$", AdminBrandListView.as_view()),
]

