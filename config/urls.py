import os
from django.urls import path, include, re_path
from django.http import HttpResponse, JsonResponse
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)
from db.models import Category, Brand, Product

def root_view(request):
    return HttpResponse("Backend Running...")

def api_root_view(request):
    return JsonResponse({"success": True, "message": "Backend Running..."})

def health_view(request):
    is_prod = not os.getenv("DEBUG", "True").lower() in ("true", "1")
    database_status = "CONNECTED"
    cat_count = None
    brand_count = None
    prod_count = None
    error_msg = None

    try:
        cat_count = Category.objects.count()
        brand_count = Brand.objects.count()
        prod_count = Product.objects.count()
    except Exception as err:
        database_status = "ERROR"
        error_msg = str(err)

    status_code = 503 if database_status == "ERROR" else 200
    return JsonResponse({
        "server": "UP",
        "timestamp": os.getenv("TIMESTAMP", ""),
        "environment": {
            "nodeEnv": "production" if is_prod else "development",
            "isVercel": False,
            "dbMode": "production" if is_prod else "local",
            "hasDatabaseUrl": bool(os.getenv("DATABASE_URL")),
            "hasRedis": bool(os.getenv("UPSTASH_REDIS_REST_URL")),
        },
        "database": {
            "status": database_status,
            "categoriesCount": cat_count,
            "brandsCount": brand_count,
            "productsCount": prod_count,
            "error": error_msg,
        }
    }, status=status_code)

urlpatterns = [
    re_path(r"^$", root_view),
    re_path(r"^api/?$", api_root_view),
    re_path(r"^api/health/?$", health_view),

    # OpenAPI 3.0 Schema & Swagger UI Documentation
    re_path(r"^api/schema/?$", SpectacularAPIView.as_view(), name="schema"),
    re_path(r"^api/schema/json/?$", SpectacularAPIView.as_view(), name="schema-json"),
    re_path(r"^api-docs\.json$", SpectacularAPIView.as_view()),
    re_path(r"^api/docs/?$", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    re_path(r"^swagger/?$", SpectacularSwaggerView.as_view(url_name="schema")),
    re_path(r"^api-docs/?$", SpectacularSwaggerView.as_view(url_name="schema")),
    re_path(r"^api/redoc/?$", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),

    re_path(r"^api/auth/", include("routes.auth.urls")),
    re_path(r"^api/products/?", include("routes.products.urls")),
    re_path(r"^api/categories/?", include("routes.categories.urls")),
    re_path(r"^api/cart/?", include("routes.cart.urls")),
    re_path(r"^api/wishlist/?", include("routes.wishlist.urls")),
    re_path(r"^api/addresses/?", include("routes.addresses.urls")),
    re_path(r"^api/orders/?", include("routes.orders.urls")),
    re_path(r"^api/payment/?", include("routes.payment.urls")),
    re_path(r"^api/delivery/?", include("routes.delivery.urls")),
    re_path(r"^api/admin/?", include("routes.admin.urls")),
]

