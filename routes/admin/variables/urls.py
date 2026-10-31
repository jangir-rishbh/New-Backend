from django.urls import re_path
from .views import AdminVariableListView, AdminVariableDetailView

urlpatterns = [
    re_path(r"^(?P<pk>\d+)/?$", AdminVariableDetailView.as_view()),
    re_path(r"^/?$", AdminVariableListView.as_view()),
]

