"""
Redis client singleton and utility functions.

Provides:
- Redis connection pool management
- Atomic operations for import preview data
- Cache helpers with TTL
- Session-based transactions
"""
import redis
import redis.exceptions
import json
from typing import Optional, Any, Dict
from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger(__name__)


class RedisClient:
    """Singleton Redis connection pool"""
    _instance: Optional[redis.Redis] = None

    @classmethod
    def get_client(cls) -> redis.Redis:
        """Get or create Redis connection"""
        if cls._instance is None:
            try:
                cls._instance = redis.from_url(
                    settings.REDIS_URL,
                    decode_responses=True,
                    socket_connect_timeout=10,
                    socket_keepalive=True,
                    retry_on_timeout=True
                )
                # Test connection
                cls._instance.ping()
                logger.info(f"Redis connected: {settings.REDIS_HOST}:{settings.REDIS_PORT}")
            except (redis.exceptions.RedisError, ConnectionError) as e:
                logger.error(f"Redis connection failed: {type(e).__name__}: {e}")
                raise
        return cls._instance

    @classmethod
    def close(cls) -> None:
        """Close Redis connection"""
        if cls._instance:
            cls._instance.close()
            cls._instance = None
            logger.info("Redis connection closed")


def get_redis() -> redis.Redis:
    """Get Redis client instance"""
    return RedisClient.get_client()


# Import preview cache operations
def cache_import_preview(import_id: str, preview_data: str, ttl: int = None) -> bool:
    """
    Cache import preview data with atomic write.

    Args:
        import_id: Unique import session ID
        preview_data: JSON string of ImportPreviewData
        ttl: Time to live in seconds (defaults to REDIS_IMPORT_PREVIEW_TTL)

    Returns:
        True if set successfully
    """
    if ttl is None:
        ttl = settings.REDIS_IMPORT_PREVIEW_TTL

    try:
        client = get_redis()
        key = f"import:{import_id}"
        result = client.set(key, preview_data, ex=ttl)
        logger.debug(f"Cached import preview: {key} (ttl={ttl}s)")
        return result
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis set failed for key={key!r}: {type(e).__name__}: {e}")
        return False


def get_import_preview(import_id: str) -> Optional[str]:
    """
    Atomically get and delete import preview data (idempotence).

    CRITICAL: Uses pipeline to ensure GET and DEL happen in same Redis cycle.
    This prevents double-click processing window.

    Args:
        import_id: Unique import session ID

    Returns:
        Preview data JSON string, or None if not found/already retrieved
    """
    try:
        client = get_redis()
        key = f"import:{import_id}"

        # Atomic GET + DEL in single pipeline
        pipe = client.pipeline()
        pipe.get(key)
        pipe.delete(key)
        results = pipe.execute()

        preview_data = results[0]
        if preview_data:
            logger.debug(f"Retrieved and deleted import preview: {key}")
        else:
            logger.warning(f"Import preview not found or already retrieved: {key}")

        return preview_data
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis pipeline failed for key={key!r}: {type(e).__name__}: {e}")
        return None


def delete_import_preview(import_id: str) -> bool:
    """
    Explicitly delete import preview data.

    Args:
        import_id: Unique import session ID

    Returns:
        True if deleted
    """
    try:
        client = get_redis()
        key = f"import:{import_id}"
        result = client.delete(key)
        if result:
            logger.debug(f"Deleted import preview: {key}")
        return result > 0
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis delete failed for key={key!r}: {type(e).__name__}: {e}")
        return False


# General cache operations
def cache_set(key: str, value: str, ttl: int = None, prefix: str = "cache") -> bool:
    """
    Set cache value with TTL.

    Args:
        key: Cache key (will be prefixed with prefix:)
        value: JSON string or plain string
        ttl: Time to live in seconds
        prefix: Cache key prefix

    Returns:
        True if set successfully
    """
    try:
        client = get_redis()
        full_key = f"{prefix}:{key}"
        result = client.set(full_key, value, ex=ttl)
        return result
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis set failed for key={full_key!r}: {type(e).__name__}: {e}")
        return False


def cache_get(key: str, prefix: str = "cache") -> Optional[str]:
    """
    Get cache value.

    Args:
        key: Cache key
        prefix: Cache key prefix

    Returns:
        Cached value or None if not found
    """
    try:
        client = get_redis()
        full_key = f"{prefix}:{key}"
        return client.get(full_key)
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis get failed for key={full_key!r}: {type(e).__name__}: {e}")
        return None


def cache_delete(key: str, prefix: str = "cache") -> bool:
    """
    Delete cache value.

    Args:
        key: Cache key
        prefix: Cache key prefix

    Returns:
        True if deleted
    """
    try:
        client = get_redis()
        full_key = f"{prefix}:{key}"
        result = client.delete(full_key)
        return result > 0
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis delete failed for key={full_key!r}: {type(e).__name__}: {e}")
        return False


def cache_exists(key: str, prefix: str = "cache") -> bool:
    """
    Check if cache key exists.

    Args:
        key: Cache key
        prefix: Cache key prefix

    Returns:
        True if key exists
    """
    try:
        client = get_redis()
        full_key = f"{prefix}:{key}"
        return client.exists(full_key) > 0
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis exists failed for key={full_key!r}: {type(e).__name__}: {e}")
        return False


def cache_increment(key: str, amount: int = 1, prefix: str = "cache") -> Optional[int]:
    """
    Increment counter in cache.

    Args:
        key: Cache key
        amount: Increment amount
        prefix: Cache key prefix

    Returns:
        New counter value or None on error
    """
    try:
        client = get_redis()
        full_key = f"{prefix}:{key}"
        return client.incrby(full_key, amount)
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis incrby failed for key={full_key!r}: {type(e).__name__}: {e}")
        return None


# Bulk operations
def cache_mget(keys: list, prefix: str = "cache") -> Dict[str, Optional[str]]:
    """
    Get multiple cache values.

    Args:
        keys: List of cache keys
        prefix: Cache key prefix

    Returns:
        Dictionary mapping keys to values (None if not found)
    """
    try:
        client = get_redis()
        full_keys = []
        for k in keys:
            full_keys.append(f"{prefix}:{k}")
        values = client.mget(full_keys)
        return dict(zip(keys, values))
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis mget failed for keys={keys}: {type(e).__name__}: {e}")
        result_dict = {}
        for k in keys:
            result_dict[k] = None
        return result_dict


def cache_mset(data: Dict[str, str], ttl: int = None, prefix: str = "cache") -> bool:
    """
    Set multiple cache values (without TTL per key, all share same TTL).

    Args:
        data: Dictionary of key: value pairs
        ttl: Time to live in seconds (applied to all)
        prefix: Cache key prefix

    Returns:
        True if all set successfully
    """
    try:
        client = get_redis()

        # Build full keys
        pipe = client.pipeline()
        for k, v in data.items():
            full_key = f"{prefix}:{k}"
            pipe.set(full_key, v, ex=ttl)

        results = pipe.execute()
        return all(results)
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis mset failed: {type(e).__name__}: {e}")
        return False


# Pattern-based operations
def cache_delete_pattern(pattern: str, prefix: str = "cache") -> int:
    """
    Delete all keys matching pattern.

    Args:
        pattern: Redis key pattern (e.g., "session:*")
        prefix: Cache key prefix to prepend

    Returns:
        Number of keys deleted
    """
    try:
        client = get_redis()
        full_pattern = f"{prefix}:{pattern}"
        keys = client.keys(full_pattern)
        if keys:
            return client.delete(*keys)
        return 0
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis keys/delete failed for pattern={full_pattern!r}: {type(e).__name__}: {e}")
        return 0


# Health check
def redis_health_check() -> bool:
    """
    Check Redis connection health.

    Returns:
        True if Redis is accessible
    """
    try:
        client = get_redis()
        return client.ping()
    except (redis.exceptions.RedisError, ConnectionError) as e:
        logger.warning(f"Redis health check failed: {type(e).__name__}: {e}")
        return False
