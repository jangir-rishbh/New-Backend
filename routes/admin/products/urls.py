from django.urls import re_path
from .views import (
    AdminProductListView,
    AdminProductDetailView,
    AdminProductBulkDeleteView,
    AdminProductSeedCatalogView,
    AdminVariantListView,
    AdminVariantDetailView,
)

urlpatterns = [
    re_path(r"^bulk/?$", AdminProductBulkDeleteView.as_view()),
    re_path(r"^seed/catalog/?$", AdminProductSeedCatalogView.as_view()),
    re_path(r"^(?P<product_id>\d+)/variants/(?P<variant_id>\d+)/?$", AdminVariantDetailView.as_view()),
    re_path(r"^(?P<product_id>\d+)/variants/?$", AdminVariantListView.as_view()),
    re_path(r"^(?P<pk>\d+)/?$", AdminProductDetailView.as_view()),
    re_path(r"^/?$", AdminProductListView.as_view()),
]

