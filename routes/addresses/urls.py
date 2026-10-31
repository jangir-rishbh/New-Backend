from django.urls import re_path
from routes.addresses.views import AddressListView, AddressDetailView, AddressDispatchView

urlpatterns = [
    re_path(r"^$", AddressListView.as_view()),
    re_path(r"^(?P<pk>[^/]+)/default/?$", AddressDetailView.as_view()),
    re_path(r"^(?P<identifier>[^/]+)/?$", AddressDispatchView.as_view()),
]

