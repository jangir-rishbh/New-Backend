from django.urls import re_path
from .views import AdminUserListView, AdminUserDetailView

urlpatterns = [
    re_path(r"^(?P<pk>\d+)/?$", AdminUserDetailView.as_view()),
    re_path(r"^/?$", AdminUserListView.as_view()),
]

