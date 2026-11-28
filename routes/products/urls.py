from django.urls import re_path
from routes.products.views import ProductListView, ProductDetailView

urlpatterns = [
    re_path(r"^$", ProductListView.as_view()),
    re_path(r"^(?P<pk>[\w-]+)/?$", ProductDetailView.as_view()),
]

