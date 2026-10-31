from django.urls import re_path
from .views import AdminCategoryListView, AdminCategoryDetailView

urlpatterns = [
    re_path(r"^(?P<pk>\d+)/?$", AdminCategoryDetailView.as_view()),
    re_path(r"^/?$", AdminCategoryListView.as_view()),
]

