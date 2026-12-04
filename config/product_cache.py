import os
import json
import time
import math
import random
import string
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from config.redis_client import redis_client

DEFAULT_TTLS = {
    # Storefront Catalog
    "productDetails": 86400,        # 24 hours (auto-invalidated on admin edits)
    "productListings": 300,          # 5 minutes
    "categories": 300,               # 5 minutes
    "homepage": 120,                 # 2 minutes

    # Admin Panel
    "adminProductsList": 300,        # 5 minutes
    "adminDashboardSummary": 60,     # 1 minute

    # Auth & Security (Redis)
    "otpExpiry": 300,                # 5 minutes
    "otpCooldown": 30,               # 30 seconds
    "tokenRevocation": 600,          # 10 minutes
    "refreshTokenGrace": 15,         # 15 seconds
}

TTL_LIMITS = {
    "min": 5,
    "max": 604800,
}

MAX_ACTIVITY_EVENTS = 500

ENV_PREFIX = os.getenv("DB_MODE", "local").strip().lower()

class KEYS:
    @staticmethod
    def productDetail(product_id): return f"{ENV_PREFIX}:storefront:product:{product_id}"
    @staticmethod
    def productSlugDetail(slug): return f"{ENV_PREFIX}:storefront:product:slug:{slug}"
    catalogVersion = f"{ENV_PREFIX}:storefront:catalog:version"
    @staticmethod
    def listing(version, query_hash): return f"{ENV_PREFIX}:storefront:listing:v{version}:{query_hash}"
    @staticmethod
    def category(version, category_id): return f"{ENV_PREFIX}:storefront:category:v{version}:{category_id}"
    @staticmethod
    def categoriesTree(version): return f"{ENV_PREFIX}:storefront:categories:tree:v{version}"
    @staticmethod
    def homepage(version): return f"{ENV_PREFIX}:storefront:homepage:v{version}"
    @staticmethod
    def adminProductList(version, query_hash): return f"{ENV_PREFIX}:admin:products:v{version}:{query_hash}"
    settings = f"{ENV_PREFIX}:storefront:settings:ttl"
    metrics = f"{ENV_PREFIX}:storefront:metrics"
    lastInvalidated = f"{ENV_PREFIX}:storefront:last_invalidated_at"
    activityList = f"{ENV_PREFIX}:storefront:activity:events"

def safe_parse(val):
    if val is None:
        return None
    if isinstance(val, (dict, list)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return val

_bg_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="cache_bg")

def _async_record_metric(metric_type: str):
    try:
        redis_client.hincrby(KEYS.metrics, metric_type, 1)
    except Exception:
        pass

def record_metric(metric_type: str):
    try:
        _bg_executor.submit(_async_record_metric, metric_type)
    except Exception as err:
        print(f"[Cache Metric Error] Failed to record {metric_type}: {err}")

def _async_record_cache_activity(event: dict):
    try:
        redis_client.lpush(KEYS.activityList, json.dumps(event))
        redis_client.ltrim(KEYS.activityList, 0, MAX_ACTIVITY_EVENTS - 1)
    except Exception:
        pass

def record_cache_activity(event_type, product_id=None, product_name=None, endpoint="", response_time_ms=0, status="cached", details=None):
    try:
        rand_str = ''.join(random.choices(string.ascii_lowercase + string.digits, k=5))
        event = {
            "id": f"evt_{int(time.time() * 1000)}_{rand_str}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "eventType": str(event_type).upper(),
            "productId": int(product_id) if product_id else None,
            "productName": str(product_name)[:100] if product_name else None,
            "endpoint": str(endpoint)[:100],
            "responseTimeMs": round(float(response_time_ms or 0), 2),
            "status": str(status or "cached"),
            "details": str(details)[:120] if details else None,
        }
        _bg_executor.submit(_async_record_cache_activity, event)

    except Exception as err:
        print(f"[Cache Activity Log Warning]: {err}")

def get_cache_activity(limit=20, page=1, event_type=None, search=None):
    try:
        raw_events = redis_client.lrange(KEYS.activityList, 0, MAX_ACTIVITY_EVENTS - 1) or []
        events = [safe_parse(e) for e in raw_events if e]

        filtered = []
        for e in events:
            if not isinstance(e, dict): continue
            if event_type and e.get("eventType") != str(event_type).upper():
                continue
            if search:
                s_lower = str(search).lower()
                p_name = (e.get("productName") or "").lower()
                p_id = str(e.get("productId") or "")
                details = (e.get("details") or "").lower()
                endpoint = (e.get("endpoint") or "").lower()
                if not (s_lower in p_name or s_lower in p_id or s_lower in details or s_lower in endpoint):
                    continue
            filtered.append(e)

        total = len(filtered)
        start = (page - 1) * limit
        end = start + limit
        paginated = filtered[start:end]

        return {
            "events": paginated,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": math.ceil(total / limit) if limit else 1,
            }
        }
    except Exception as err:
        print(f"[Get Cache Activity Error]: {err}")
        return {"events": [], "pagination": {"page": page, "limit": limit, "total": 0, "totalPages": 0}}

def get_cache_status():
    if getattr(redis_client, "is_noop", False):
        return {
            "status": "disabled",
            "message": "Redis is not configured. Cache bypass active.",
            "latencyMs": 0,
            "connected": False,
        }
    try:
        t0 = time.time()
        redis_client.set("storefront:health_check", "ok", ex=10)
        pong = redis_client.get("storefront:health_check")
        latency = round((time.time() - t0) * 1000, 2)
        return {
            "status": "connected" if pong == "ok" else "degraded",
            "message": "Redis is operational.",
            "latencyMs": latency,
            "connected": True,
        }
    except Exception as err:
        return {
            "status": "error",
            "message": str(err),
            "latencyMs": 0,
            "connected": False,
        }

def get_cache_metrics():
    try:
        raw = redis_client.hgetall(KEYS.metrics) or {}
        hits = int(raw.get("hits") or 0)
        misses = int(raw.get("misses") or 0)
        errors = int(raw.get("errors") or 0)
        invalidations = int(raw.get("invalidations") or 0)
        total = hits + misses
        hit_rate = round((hits / total) * 100, 2) if total > 0 else 0.0

        last_inv = redis_client.get(KEYS.lastInvalidated)
        return {
            "hits": hits,
            "misses": misses,
            "errors": errors,
            "invalidations": invalidations,
            "hitRate": hit_rate,
            "lastInvalidatedAt": last_inv or None,
        }
    except Exception as err:
        return {"hits": 0, "misses": 0, "errors": 0, "invalidations": 0, "hitRate": 0.0, "lastInvalidatedAt": None}

def get_cache_settings():
    try:
        raw = redis_client.hgetall(KEYS.settings) or {}
        settings = dict(DEFAULT_TTLS)
        for k in settings:
            if k in raw and raw[k]:
                try:
                    val = int(raw[k])
                    if TTL_LIMITS["min"] <= val <= TTL_LIMITS["max"]:
                        settings[k] = val
                except ValueError:
                    pass
        return settings
    except Exception:
        return dict(DEFAULT_TTLS)

def update_cache_settings(new_settings: dict):
    settings = get_cache_settings()
    updated = {}
    for k, v in new_settings.items():
        if k in DEFAULT_TTLS and v is not None:
            try:
                num = int(v)
                if num < TTL_LIMITS["min"] or num > TTL_LIMITS["max"]:
                    raise ValueError(f"{k} must be between {TTL_LIMITS['min']} and {TTL_LIMITS['max']} seconds.")
                settings[k] = num
                updated[k] = str(num)
            except (ValueError, TypeError) as err:
                raise ValueError(str(err))

    if updated:
        try:
            for k, val in updated.items():
                redis_client.hset(KEYS.settings, k, val)
        except Exception as err:
            raise RuntimeError(f"Failed to update cache settings in Redis: {err}")
    return settings

_catalog_version_cache = {"version": 1, "expires_at": 0.0}

def get_catalog_version():
    global _catalog_version_cache
    now = time.time()
    if now < _catalog_version_cache["expires_at"]:
        return _catalog_version_cache["version"]
    try:
        version = redis_client.get(KEYS.catalogVersion)
        if version is None:
            redis_client.set(KEYS.catalogVersion, "1")
            return 1
        v = int(version)
        _catalog_version_cache = {"version": v, "expires_at": now + 3.0}
        return v
    except Exception:
        return 1

def get_cache(key: str):
    if not key or getattr(redis_client, "is_noop", False):
        return None
    try:
        val = redis_client.get(key)
        if val is None:
            record_metric("misses")
            return None
        record_metric("hits")
        return safe_parse(val)
    except Exception as err:
        record_metric("errors")
        print(f"[Cache GET Error for {key}]: {err}")
        return None

def set_cache(key: str, data, ttl: int = 60):
    if not key or getattr(redis_client, "is_noop", False):
        return False
    try:
        payload = json.dumps(data) if not isinstance(data, str) else data
        redis_client.set(key, payload, ex=ttl)
        return True
    except Exception as err:
        print(f"[Cache SET Error for {key}]: {err}")
        return False

def get_admin_product_list_cache(query_hash: str):
    v = get_catalog_version()
    key = KEYS.adminProductList(v, query_hash)
    return get_cache(key)

def set_admin_product_list_cache(query_hash: str, data, ttl: int = None):
    if ttl is None:
        try:
            ttl = get_cache_settings().get("adminProductsList", 300)
        except Exception:
            ttl = 300
    v = get_catalog_version()
    key = KEYS.adminProductList(v, query_hash)
    return set_cache(key, data, ttl=ttl)

def _notify_frontend_revalidation(tag="products", path=None, paths=None, product_id=None, slug=None):
    def _ping():
        urls = []
        env_url = os.getenv("STOREFRONT_REVALIDATE_URL", "").strip()
        if env_url:
            urls.append(env_url)
        if ENV_PREFIX == "production":
            if "https://www.mababa.store/api/revalidate" not in urls:
                urls.append("https://www.mababa.store/api/revalidate")
        else:
            urls.append("http://127.0.0.1:3000/api/revalidate")
            if env_url and env_url not in urls:
                urls.append(env_url)

        secret = os.getenv("STOREFRONT_REVALIDATE_SECRET", "mb-secret-revalidate-token")

        all_paths = list(paths or [])
        if path and path not in all_paths:
            all_paths.append(path)

        payload_dict = {
            "secret": secret,
            "tag": tag,
            "productId": product_id,
            "slug": slug,
            "paths": all_paths,
        }
        if path:
            payload_dict["path"] = path
        payload = json.dumps(payload_dict).encode("utf-8")

        for u in list(dict.fromkeys(urls)):
            try:
                import urllib.request
                req = urllib.request.Request(
                    u,
                    data=payload,
                    headers={"Content-Type": "application/json", "User-Agent": "DjangoBackend/1.0"}
                )
                with urllib.request.urlopen(req, timeout=1.5):
                    pass
            except Exception:
                pass
    try:
        fut = _bg_executor.submit(_ping)
        if ENV_PREFIX == "production":
            # Await briefly in serverless runtime so Vercel doesn't freeze background thread before POST completes
            try:
                fut.result(timeout=1.6)
            except Exception:
                pass
    except Exception:
        pass

def invalidate_dashboard_cache():
    try:
        for prefix in ("production", "local"):
            redis_client.delete(f"{prefix}:admin:dashboard:summary")
    except Exception:
        pass

def invalidate_delivery_cache():
    try:
        for prefix in ("production", "local"):
            redis_client.delete(f"{prefix}:delivery:config")
    except Exception:
        pass

def invalidate_catalog_cache():
    global _catalog_version_cache
    _catalog_version_cache["expires_at"] = 0.0
    try:
        from utils.product_helpers import invalidate_in_memory_categories_cache
        invalidate_in_memory_categories_cache()
    except Exception:
        pass
    _notify_frontend_revalidation()
    invalidate_dashboard_cache()
    try:
        try:
            redis_client.incrby(KEYS.catalogVersion, 1)
        except Exception:
            pass
        now_iso = datetime.now(timezone.utc).isoformat()
        try:
            redis_client.set(KEYS.lastInvalidated, now_iso)
        except Exception:
            pass
        record_metric("invalidations")
        record_cache_activity(
            event_type="INVALIDATE_CATALOG",
            endpoint="/api/admin/cache/clear-all",
            status="success",
            details="Entire catalog listing cache invalidated (version bumped)."
        )
        return {"success": True, "timestamp": now_iso}
    except Exception as err:
        return {"success": False, "error": str(err)}

def invalidate_product_cache(product_id: int, slug: str = None, extra_slugs: list = None, category_slug: str = None, extra_paths: list = None):
    root_slug = None
    try:
        from routes.products.models import Product
        prod = Product.objects.select_related("category__parent__parent").filter(id=product_id).first()
        if prod:
            if not slug:
                slug = prod.slug
            cat = getattr(prod, "category", None)
            if cat:
                if not category_slug:
                    category_slug = cat.slug
                curr = cat
                while getattr(curr, "parent", None):
                    curr = curr.parent
                root_slug = curr.slug
    except Exception:
        pass

    slugs_to_clear = set()
    if slug:
        slugs_to_clear.add(slug)
    if extra_slugs:
        for s in extra_slugs:
            if s:
                slugs_to_clear.add(s)

    paths = [f"/product/{product_id}"]
    for s in slugs_to_clear:
        paths.append(f"/product/{s}")
        if root_slug and category_slug:
            clean_sub = category_slug[len(root_slug) + 1:] if category_slug.startswith(f"{root_slug}-") else category_slug
            paths.append(f"/{root_slug}/{clean_sub}/{s}")
    if category_slug:
        paths.append(f"/category/{category_slug}")
    if root_slug:
        paths.append(f"/category/{root_slug}")
    if extra_paths:
        for p in extra_paths:
            if p and p not in paths:
                paths.append(p)

    _notify_frontend_revalidation(
        tag="products",
        path=f"/product/{product_id}",
        paths=paths,
        product_id=product_id,
        slug=slug
    )

    try:
        keys_to_delete = [
            KEYS.productDetail(product_id),
            f"product:{product_id}",
            f"{ENV_PREFIX}:product:{product_id}",
            f"{ENV_PREFIX}:storefront:product:{product_id}",
        ]
        for s in slugs_to_clear:
            keys_to_delete.extend([
                KEYS.productSlugDetail(s),
                f"product:slug:{s}",
                f"{ENV_PREFIX}:product:slug:{s}",
                f"{ENV_PREFIX}:storefront:product:slug:{s}",
            ])

        for k in set(keys_to_delete):
            try:
                redis_client.delete(k)
            except Exception:
                pass

        # also bump catalog version to invalidate listings that might contain old pricing/stock
        try:
            redis_client.incrby(KEYS.catalogVersion, 1)
        except Exception:
            pass
        invalidate_dashboard_cache()
        record_metric("invalidations")
        record_cache_activity(
            event_type="INVALIDATE_PRODUCT",
            product_id=product_id,
            endpoint=f"/api/admin/cache/clear-product/{product_id}",
            status="success",
            details=f"Product #{product_id} and slugs {list(slugs_to_clear)} cache deleted."
        )
        return {"success": True, "productId": product_id}
    except Exception as err:
        return {"success": False, "error": str(err)}

def invalidate_categories_cache():
    try:
        from utils.product_helpers import invalidate_in_memory_categories_cache
        invalidate_in_memory_categories_cache()
    except Exception:
        pass
    _notify_frontend_revalidation(tag="categories", path="/")
    try:
        try:
            redis_client.incrby(KEYS.catalogVersion, 1)
        except Exception:
            pass
        now_iso = datetime.now(timezone.utc).isoformat()
        record_metric("invalidations")
        record_cache_activity(
            event_type="INVALIDATE_CATEGORIES",
            endpoint="/api/admin/cache/clear-categories",
            status="success",
            details="Categories taxonomy cache cleared (catalog version bumped)."
        )
        return {"success": True, "timestamp": now_iso}
    except Exception as err:
        return {"success": False, "error": str(err)}

def invalidate_homepage_cache():
    _notify_frontend_revalidation(tag="products", path="/")
    try:
        try:
            redis_client.incrby(KEYS.catalogVersion, 1)
        except Exception:
            pass
        now_iso = datetime.now(timezone.utc).isoformat()
        record_metric("invalidations")
        record_cache_activity(
            event_type="INVALIDATE_HOMEPAGE",
            endpoint="/api/admin/cache/clear-homepage",
            status="success",
            details="Homepage showcase cache cleared."
        )
        return {"success": True, "timestamp": now_iso}
    except Exception as err:
        return {"success": False, "error": str(err)}

def get_cache_key_stats():
    try:
        prefix = f"{ENV_PREFIX}:storefront:"
        raw_keys = redis_client.keys(f"{prefix}*") or []
        counts = {
            "total": len(raw_keys),
            "products": 0,
            "listings": 0,
            "categories": 0,
            "system": 0,
        }
        for k in raw_keys:
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            if ":product:" in k_str:
                counts["products"] += 1
            elif ":listing:" in k_str:
                counts["listings"] += 1
            elif ":category:" in k_str or ":categories:" in k_str:
                counts["categories"] += 1
            else:
                counts["system"] += 1
        return counts
    except Exception:
        return {"total": 0, "products": 0, "listings": 0, "categories": 0, "system": 0}

def invalidate_user_orders_cache(user_id):
    if not user_id or getattr(redis_client, "is_noop", False):
        return
    try:
        redis_client.delete(f"{ENV_PREFIX}:user:orders:{user_id}", f"user:orders:{user_id}")
    except Exception as err:
        print(f"[Cache Invalidate Orders Warning]: {err}")

