from django.urls import re_path
from routes.orders.views import (
    OrderCreateView,
    MyOrdersListView,
    OrderDetailView,
    OrderCancelView,
    OrderReturnView,
)

urlpatterns = [
    re_path(r"^$", OrderCreateView.as_view()),
    re_path(r"^my-orders/?$", MyOrdersListView.as_view()),
    re_path(r"^(?P<order_id>[^/]+)/cancel/?$", OrderCancelView.as_view()),
    re_path(r"^(?P<order_id>[^/]+)/return/?$", OrderReturnView.as_view()),
    re_path(r"^(?P<order_id>[^/]+)/?$", OrderDetailView.as_view()),
]

