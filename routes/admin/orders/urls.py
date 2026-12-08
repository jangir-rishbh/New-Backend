from django.urls import re_path
from .views import (
    AdminOrderListView,
    AdminOrderDetailView,
    AdminOrderStatusView,
    AdminOrderPaymentStatusView,
    AdminOrderNotesView,
    AdminOrderShipmentView,
    AdminOrderFetchWaybillView,
    AdminOrderCodView,
    AdminOrderRefundView,
)

urlpatterns = [
    re_path(r"^(?P<order_id>[^/]+)/status/?$", AdminOrderStatusView.as_view()),
    re_path(r"^(?P<order_id>[^/]+)/payment-status/?$", AdminOrderPaymentStatusView.as_view()),
    re_path(r"^(?P<order_id>[^/]+)/notes/?$", AdminOrderNotesView.as_view()),
    re_path(r"^(?P<order_id>[^/]+)/shipment/?$", AdminOrderShipmentView.as_view()),
    re_path(r"^(?P<order_id>[^/]+)/fetch-waybill/?$", AdminOrderFetchWaybillView.as_view()),
    re_path(r"^(?P<order_id>[^/]+)/cod/?$", AdminOrderCodView.as_view()),
    re_path(r"^(?P<order_id>[^/]+)/refund/?$", AdminOrderRefundView.as_view()),
    re_path(r"^(?P<order_id>[^/]+)/?$", AdminOrderDetailView.as_view()),
    re_path(r"^/?$", AdminOrderListView.as_view()),
]

