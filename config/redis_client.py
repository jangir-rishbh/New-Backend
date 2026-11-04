import os
import logging
from pathlib import Path
from dotenv import load_dotenv
from upstash_redis import Redis as UpstashRedis

logger = logging.getLogger(__name__)

# Ensure .env is loaded reliably from backend root
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BASE_DIR / ".env")

class NoopRedisClient:
    """Safe no-op fallback when Redis is unconfigured or unavailable."""
    is_noop = True

    def get(self, key): return None
    def set(self, key, value, ex=None): return None
    def setex(self, key, time, value): return None
    def delete(self, *keys): return 0
    def expire(self, key, seconds): return 0
    def ttl(self, key): return -2
    def keys(self, pattern="*"): return []
    def mget(self, *keys): return []
    def hget(self, name, key): return None
    def hset(self, name, key=None, value=None, mapping=None, values=None): return 0
    def hgetall(self, name): return {}
    def hincrby(self, name, key, amount=1): return 0
    def lpush(self, name, *values): return 0
    def rpush(self, name, *values): return 0
    def ltrim(self, name, start, stop): return None
    def lrange(self, name, start, stop): return []
    def flushall(self): return None
    def eval(self, script, keys=None, args=None): return None

def redis_hset(client, key, data_dict):
    """Unified hset helper supporting Upstash Redis (values=dict), standard redis (mapping=dict), and field/value."""
    if not client or getattr(client, "is_noop", False):
        return 0
    try:
        # Upstash Redis uses 'values' keyword argument
        return client.hset(key, values=data_dict)
    except TypeError:
        try:
            # Standard redis-py uses 'mapping' keyword argument
            return client.hset(key, mapping=data_dict)
        except TypeError:
            # Fallback to single field-value calls
            for f, v in data_dict.items():
                client.hset(key, f, v)
            return len(data_dict)

def get_redis_client():
    url = os.getenv("UPSTASH_REDIS_REST_URL", "").strip()
    token = os.getenv("UPSTASH_REDIS_REST_TOKEN", "").strip()

    if url and token and url.startswith("http"):
        try:
            client = UpstashRedis(url=url, token=token)
            # monkey-patch is_noop
            client.is_noop = False
            return client
        except Exception as err:
            logger.warning(f"⚠️ [Redis] Failed to initialize Upstash Redis: {err}")
            return NoopRedisClient()
    else:
        logger.info("ℹ️ [Redis] UPSTASH_REDIS_REST_URL or TOKEN not configured. Caching is disabled (safe bypass).")
        return NoopRedisClient()

redis_client = get_redis_client()

