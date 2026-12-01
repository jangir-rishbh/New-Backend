import os
import re
from urllib.parse import urlparse
from dotenv import load_dotenv

load_dotenv()

LOCAL_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3001",
    "http://localhost:3002",
    "http://127.0.0.1:3002",
    "http://localhost:3003",
    "http://127.0.0.1:3003",
    "http://localhost:8081",
    "http://localhost:19006",
]

PRODUCTION_ORIGINS = [
    "https://mababa.store",
    "https://www.mababa.store",
    "https://admin.mababa.store",
]

PROJECT_VERCEL_ROOTS = [
    "ma-baba-admin.vercel.app",
    "ma-baba-new-admin.vercel.app",
    "new-admin.vercel.app",
    "flutter-super-admin-panel.vercel.app",
    "ma-baba-cloth-store.vercel.app",
    "ma-baba-cloth-store-v2-frontend.vercel.app",
]

PROJECT_VERCEL_PREVIEW_REGEX = re.compile(
    r"^(?:(?:ma-baba|mababa|new-admin|flutter-super-admin)(?:-[a-z0-9]+)*)\.vercel\.app$",
    re.IGNORECASE
)

def is_project_vercel_preview(hostname: str) -> bool:
    if not hostname:
        return False
    lower = hostname.lower()
    if lower in PROJECT_VERCEL_ROOTS:
        return True
    return bool(PROJECT_VERCEL_PREVIEW_REGEX.match(lower))

def build_allowed_origins():
    env_str = os.getenv("ALLOWED_ORIGINS") or os.getenv("FRONTEND_URL") or ""
    from_env = [o.strip() for o in env_str.split(",") if o.strip()]
    merged = list(dict.fromkeys(LOCAL_ORIGINS + PRODUCTION_ORIGINS + from_env))
    return merged

ALLOWED_ORIGINS = build_allowed_origins()

def is_allowed_origin(origin: str) -> bool:
    if not origin or not isinstance(origin, str):
        return False
    if origin in ALLOWED_ORIGINS:
        return True
    try:
        parsed = urlparse(origin)
        hostname = parsed.hostname
        protocol = parsed.scheme
        is_prod = os.getenv("NODE_ENV") == "production" or not os.getenv("DEBUG", "True").lower() in ("true", "1")

        if not is_prod and hostname in ("localhost", "127.0.0.1"):
            return True

        if protocol == "https" and hostname:
            if hostname == "mababa.store" or hostname.endswith(".mababa.store"):
                return True
            if is_project_vercel_preview(hostname):
                return True
    except Exception:
        pass
    return False

