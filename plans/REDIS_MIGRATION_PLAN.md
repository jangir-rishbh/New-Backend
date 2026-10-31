# Ma Baba Cloth Store — Redis Caching Migration Plan

---

## 1. Upstash Redis Architecture in Express

The existing implementation (`config/redis.js` & `config/productCache.js`) uses Upstash Redis via REST/HTTP or standard RESP:
- **Connection**: `UPSTASH_REDIS_REST_URL` & `UPSTASH_REDIS_REST_TOKEN`
- **Fallback**: Graceful no-op client if Redis is not configured or fails.
- **Namespaces**:
  - `storefront:product:{id}`: Individual product details cache (TTL default 60s).
  - `storefront:catalog:version`: Incremental integer version tag for instant catalog invalidation.
  - `storefront:listing:v{version}:{hash}`: Normalized query listing cache (TTL default 60s).
  - `storefront:category:v{version}:{categoryId}`: Category tree & products cache (TTL default 300s).
  - `storefront:settings:ttl`: Hash of dynamic TTL values.
  - `storefront:metrics`: Hash of `hits`, `misses`, `errors`, `invalidations`.
  - `storefront:last_invalidated_at`: ISO timestamp of last global flush.
  - `storefront:activity:events`: Bounded circular list (max 500 events) for real-time admin monitoring.
  - `otp:{email}`: Hash `{ otp, attempts }` for distributed OTP verification.
  - `cooldown:{email}`: String key with 30s TTL for atomic rate-limiting.
  - `revoked_jti:{jti}`: String key with 600s TTL for single-use password reset tokens.

---

## 2. Django Implementation Strategy

### A. Redis Client Provider (`config/redis_client.py`)
Using `upstash-redis` or `redis-py`:
```python
import os
from upstash_redis import Redis

class SafeRedisClient:
    def __init__(self):
        url = os.getenv("UPSTASH_REDIS_REST_URL")
        token = os.getenv("UPSTASH_REDIS_REST_TOKEN")
        if url and token and url.startswith("http"):
            self.client = Redis(url=url, token=token)
            self.is_noop = False
        else:
            self.client = None
            self.is_noop = True

    def get(self, key):
        if self.is_noop: return None
        try: return self.client.get(key)
        except Exception: return None

    def set(self, key, value, ex=None):
        if self.is_noop: return None
        try: return self.client.set(key, value, ex=ex)
        except Exception: return None

    # Implement incrby, hincrby, lpush, ltrim, lrange, del, eval equivalent methods...
```

### B. Catalog Invalidation Engine (`config/product_cache.py`)
1. **Catalog Versioning**: When any product is added, updated, or deleted, `incr("storefront:catalog:version")` is executed.
2. Because all listing cache keys are formatted as `storefront:listing:v{version}:{query}`, incrementing the version instantly invalidates 100% of cached listings across all users without issuing expensive scan/delete commands.
3. **Specific Product Invalidation**: When product `#123` is updated, `del("storefront:product:123")` and `incr("storefront:catalog:version")` are executed together.
4. **Circular Activity Buffer**: Log events pushed with `LPUSH` and capped at 500 via `LTRIM 0 499`.
5. **Metrics Tracker**: `HINCRBY storefront:metrics hits 1` and `HINCRBY storefront:metrics misses 1`.

---

## 3. Safe Testing & Production Isolation
- In development/testing, prefix keys or use a separate DB index / namespace so test suites never affect live production cached values.
- If Redis is unreachable, all product read APIs transparently fall back to PostgreSQL queries without crashing.

