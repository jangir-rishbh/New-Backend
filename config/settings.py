import os
import logging
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv
from config.origins import ALLOWED_ORIGINS, is_allowed_origin

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from single standard .env file (system envs take precedence)
load_dotenv(BASE_DIR / ".env", override=False)

SECRET_KEY = os.getenv("SECRET_KEY", "django-insecure-mababa-cloth-store-secret-key-prod-safe")
DEBUG = os.getenv("DEBUG", "True").lower() in ("true", "1")

ALLOWED_HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,*").split(",") if h.strip()]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "db.apps.DbConfig",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "middlewares.csrf_origin.CsrfOriginMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ==============================================================================
# DUAL-DATABASE ARCHITECTURE (STRICT SEPARATION: LOCAL SQLITE vs SUPABASE PROD)
# ==============================================================================
DB_MODE = os.getenv("DB_MODE", "local").strip().lower()

if DB_MODE == "production":
    database_url = os.getenv("DATABASE_URL", "").strip().strip('"').strip("'")
    if not database_url or not database_url.startswith("postgres"):
        raise ValueError("[ERROR] DB_MODE='production' requires a valid PostgreSQL DATABASE_URL for Supabase.")
    parsed = urlparse(database_url)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": parsed.path.lstrip("/"),
            "USER": parsed.username,
            "PASSWORD": parsed.password,
            "HOST": parsed.hostname,
            "PORT": parsed.port or 5432,
            "CONN_MAX_AGE": 600,
            "DISABLE_SERVER_SIDE_CURSORS": True,
            "OPTIONS": {
                "sslmode": "require", "connect_timeout": 5,
            },
        }
    }
    logger.info("Database mode: PRODUCTION (Supabase PostgreSQL -> host: %s, db: %s)", parsed.hostname, parsed.path.lstrip('/'))
else:
    # LOCAL MODE: Dedicated SQLite database (100% separate & isolated from Supabase)
    SQLITE_PATH = BASE_DIR / "db.sqlite3"
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": SQLITE_PATH,
        }
    }
    logger.info("Database mode: LOCAL (SQLite -> %s) [100%% Isolated from Supabase]", SQLITE_PATH.name)

SILENCED_SYSTEM_CHECKS = ['fields.W342']

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

# REST Framework Configuration
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "middlewares.authenticate.CustomJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.AllowAny",
    ),
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "utils.exceptions.custom_exception_handler",
}

# Swagger UI & OpenAPI 3.0 Configuration
SPECTACULAR_SETTINGS = {
    "TITLE": "Ma Baba Cloth Store API",
    "DESCRIPTION": (
        "Interactive REST API documentation with OpenAPI 3.0 and Swagger UI.\n\n"
        "Supports Bearer JWT authorization for testing protected customer and admin routes."
    ),
    "VERSION": "2.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVERS": [
        {"url": "http://127.0.0.1:8000", "description": "Local Development Server (Default)"},
        {"url": "http://localhost:5000", "description": "Local Port 5000 Server"},
    ],
    "SECURITY": [{"bearerAuth": []}],
    "COMPONENTS": {
        "securitySchemes": {
            "bearerAuth": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
                "description": "Enter your signed JWT access token in the format: <token>",
            }
        }
    },
    "SWAGGER_UI_SETTINGS": {
        "deepLinking": True,
        "persistAuthorization": True,
        "displayOperationId": False,
        "filter": True,
    },
    "TAGS": [
        {"name": "Auth", "description": "User authentication, JWT login, OTP verification & session refresh"},
        {"name": "Products", "description": "Storefront product listings, filtering, sorting, details & variants"},
        {"name": "Categories", "description": "Category navigation hierarchy and homepage features"},
        {"name": "Cart", "description": "User shopping cart operations"},
        {"name": "Wishlist", "description": "User wishlist management"},
        {"name": "Addresses", "description": "Customer delivery address book"},
        {"name": "Orders", "description": "Customer order creation, history, tracking, cancellation & return"},
        {"name": "Payment", "description": "Razorpay order creation & signature verification"},
        {"name": "Admin", "description": "Admin panel management: products, inventory, orders, users, cache"},
    ],
}

# CORS Configuration matching Express origins.js
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = [o for o in ALLOWED_ORIGINS if o.startswith("http")]
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    "accept",
    "accept-encoding",
    "authorization",
    "content-type",
    "dnt",
    "origin",
    "user-agent",
    "x-csrftoken",
    "x-requested-with",
    "x-admin-user-id",
    "x-app-client",
    "x-refresh-token",
]

# Custom CORS check function
def cors_allow_origin_func(origin):
    return is_allowed_origin(origin)

CORS_ALLOWED_ORIGIN_REGEXES = [
    r"^https://(?:ma-baba|mababa|new-admin|flutter-super-admin)(?:-[a-z0-9]+)*\.vercel\.app$",
    r"^http://(?:localhost|127\.0\.0\.1)(?::\d+)?$",
]

# Caching & Rate Limiting Configuration
REDIS_URL = os.getenv("REDIS_URL", "").strip()

if REDIS_URL and (REDIS_URL.startswith("redis://") or REDIS_URL.startswith("rediss://")):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
            "KEY_PREFIX": "mababa_cache",
            "TIMEOUT": 300,
        }
    }
    logger.info("Cache mode: REDIS (django.core.cache.backends.redis.RedisCache)")
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "mababa_cache",
        }
    }
    logger.info("Cache mode: LOCAL (LocMemCache fallback)")

RATELIMIT_USE_CACHE = "default"

APPEND_SLASH = False

# Security & Tokens
JWT_SECRET = os.getenv("JWT_SECRET", "0cb307523fd98ebc966cc16f1d8e672cad79b7bb7e1a4c13127a971c75b156b1")
JWT_EXPIRES_IN = os.getenv("JWT_EXPIRES_IN", "15m")
REFRESH_TOKEN_EXPIRES_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRES_DAYS", "30"))

# Upstash Redis
UPSTASH_REDIS_REST_URL = os.getenv("UPSTASH_REDIS_REST_URL", "")
UPSTASH_REDIS_REST_TOKEN = os.getenv("UPSTASH_REDIS_REST_TOKEN", "")

# Cloudinary
CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "")
CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY", "")
CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "")

# Razorpay
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")

# Email
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.mailgun.org")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
MAIL_FROM = os.getenv("MAIL_FROM", "Ma Baba Cloth Store <noreply@mababa.store>")

# SMS
TWOFACTOR_API_KEY = os.getenv("TWOFACTOR_API_KEY", "")

# File & Data Upload Limits (50 MB)
DATA_UPLOAD_MAX_MEMORY_SIZE = 52428800
FILE_UPLOAD_MAX_MEMORY_SIZE = 52428800
DATA_UPLOAD_MAX_NUMBER_FIELDS = 10240

