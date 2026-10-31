from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit
from middlewares.require_admin import IsAdminUserStrict
from config.product_cache import (
    get_cache_status,
    get_cache_metrics,
    get_cache_settings,
    update_cache_settings,
    invalidate_catalog_cache,
    invalidate_product_cache,
    get_cache_activity,
)

class AdminCacheStatusView(APIView):
    permission_classes = [IsAdminUserStrict]
    def get(self, request):
        return Response({"success": True, "data": get_cache_status()}, status=status.HTTP_200_OK)

class AdminCacheMetricsView(APIView):
    permission_classes = [IsAdminUserStrict]
    def get(self, request):
        return Response({"success": True, "data": get_cache_metrics()}, status=status.HTTP_200_OK)

class AdminCacheSettingsView(APIView):
    permission_classes = [IsAdminUserStrict]
    def get(self, request):
        return Response({"success": True, "data": get_cache_settings()}, status=status.HTTP_200_OK)
    def put(self, request):
        try:
            updated = update_cache_settings(request.data or {})
            return Response({"success": True, "message": "Cache settings updated.", "data": updated}, status=status.HTTP_200_OK)
        except Exception as err:
            return Response({"success": False, "message": str(err)}, status=status.HTTP_400_BAD_REQUEST)

@method_decorator(ratelimit(key='ip', rate='10/m', method='POST', block=True), name='post')
class AdminCacheClearAllView(APIView):
    permission_classes = [IsAdminUserStrict]
    def post(self, request):
        res = invalidate_catalog_cache()
        return Response({"success": True, "message": "Catalog cache cleared.", "data": res}, status=status.HTTP_200_OK)

@method_decorator(ratelimit(key='ip', rate='10/m', method='POST', block=True), name='post')
class AdminCacheClearProductView(APIView):
    permission_classes = [IsAdminUserStrict]
    def post(self, request, pk):
        res = invalidate_product_cache(int(pk))
        return Response({"success": True, "message": f"Cache for product #{pk} cleared.", "data": res}, status=status.HTTP_200_OK)

class AdminCacheActivityView(APIView):
    permission_classes = [IsAdminUserStrict]
    def get(self, request):
        page = int(request.query_params.get("page", 1))
        limit = int(request.query_params.get("limit", 20))
        event_type = request.query_params.get("eventType")
        search = request.query_params.get("search")
        data = get_cache_activity(limit=limit, page=page, event_type=event_type, search=search)
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

