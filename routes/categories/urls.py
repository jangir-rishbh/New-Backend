from django.urls import re_path
from routes.categories.views import CategoryTreeListView, CategoryDetailView

urlpatterns = [
    re_path(r"^$", CategoryTreeListView.as_view()),
    re_path(r"^(?P<slug>[^/]+)/?$", CategoryDetailView.as_view()),
]

