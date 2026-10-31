from django.urls import re_path
from routes.profile.views import (
    ProfileDetailView,
    ProfileImageUploadView,
    ProfileChangePasswordView,
)

urlpatterns = [
    re_path(r"^(?P<email>[^/]+)/image/?$", ProfileImageUploadView.as_view()),
    re_path(r"^(?P<email>[^/]+)/change-password/?$", ProfileChangePasswordView.as_view()),
    re_path(r"^(?P<email>[^/]+)/?$", ProfileDetailView.as_view()),
]

