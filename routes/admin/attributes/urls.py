from django.urls import re_path
from .views import AdminAttributeListView, AdminAttributeDetailView

urlpatterns = [
    re_path(r"^(?P<pk>\d+)/?$", AdminAttributeDetailView.as_view()),
    re_path(r"^/?$", AdminAttributeListView.as_view()),
]
