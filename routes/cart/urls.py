from django.urls import re_path
from routes.cart.views import CartListView, CartItemDetailView

urlpatterns = [
    re_path(r"^$", CartListView.as_view()),
    re_path(r"^(?P<user_id>\d+)/?$", CartListView.as_view()),
    re_path(r"^(?P<pk>\d+)/?$", CartItemDetailView.as_view()),
]

