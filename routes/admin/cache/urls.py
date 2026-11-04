from django.urls import re_path
from .views import (
    AdminCacheStatusView,
    AdminCacheMetricsView,
    AdminCacheSettingsView,
    AdminCacheClearAllView,
    AdminCacheClearProductView,
    AdminCacheClearCategoriesView,
    AdminCacheClearHomepageView,
    AdminCacheKeyStatsView,
    AdminCacheActivityView,
)

urlpatterns = [
    re_path(r"^status/?$", AdminCacheStatusView.as_view()),
    re_path(r"^metrics/?$", AdminCacheMetricsView.as_view()),
    re_path(r"^settings/?$", AdminCacheSettingsView.as_view()),
    re_path(r"^clear-all/?$", AdminCacheClearAllView.as_view()),
    re_path(r"^clear-product/(?P<pk>\d+)/?$", AdminCacheClearProductView.as_view()),
    re_path(r"^clear-categories/?$", AdminCacheClearCategoriesView.as_view()),
    re_path(r"^clear-homepage/?$", AdminCacheClearHomepageView.as_view()),
    re_path(r"^key-stats/?$", AdminCacheKeyStatsView.as_view()),
    re_path(r"^activity/?$", AdminCacheActivityView.as_view()),
]
