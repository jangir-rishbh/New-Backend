from django.urls import re_path
from routes.wishlist.views import WishlistListView, WishlistItemDetailView

urlpatterns = [
    re_path(r"^$", WishlistListView.as_view()),
    re_path(r"^(?P<user_id>\d+)/?$", WishlistListView.as_view()),
    re_path(r"^(?P<pk>\d+)/?$", WishlistItemDetailView.as_view()),
]

