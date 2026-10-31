from django.urls import re_path
from routes.payment.views import RazorpayCreateOrderView, RazorpayVerifyView

urlpatterns = [
    re_path(r"^create-order/?$", RazorpayCreateOrderView.as_view()),
    re_path(r"^verify/?$", RazorpayVerifyView.as_view()),
]

