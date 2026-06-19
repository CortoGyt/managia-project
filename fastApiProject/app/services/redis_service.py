"""
Redis service layer - High-level operations for application needs.

Provides:
- ImportPreviewService: Manages CSV import preview caching
- CacheService: Generic caching with business logic
"""
from typing import Optional, Dict, Any
import json
from datetime import datetime
import redis.exceptions

from fastApiProject.app.core.redis_client import (
    cache_import_preview, get_import_preview, delete_import_preview,
    cache_set, cache_get, cache_delete, cache_exists,
    redis_health_check, get_redis
)
from fastApiProject.app.core.config import settings
from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.models.redis_models import ImportPreviewData

logger = get_logger(__name__)


class ImportPreviewService:
    """
    Manage CSV import preview data in Redis.

    Workflow:
    1. cache_preview(): User uploads CSV, preview generated, cached in Redis
    2. get_preview(): User views preview, data retrieved from cache
    3. confirm_import(): User confirms, data atomically removed from cache

    Idempotence: GET + DEL atomic in single Redis cycle prevents double-click
    processing window.
    """

    @staticmethod
    def cache_preview(
        import_id: str,
        preview_data: ImportPreviewData,
        ttl: Optional[int] = None
    ) -> bool:
        """
        Cache import preview data.

        Args:
            import_id: Unique import session ID (UUID recommended)
            preview_data: ImportPreviewData model instance
            ttl: Time to live in seconds (defaults to 1 hour)

        Returns:
            True if cached successfully
        """
        try:
            json_str = preview_data.to_redis_json()
            result = cache_import_preview(import_id, json_str, ttl=ttl)

            if result:
                logger.info(
                    f"Cached import preview: {import_id} "
                    f"({preview_data.valid_count} valid, {preview_data.invalid_count} invalid)"
                )
            else:
                logger.error(f"Failed to cache import preview: {import_id}")

            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error caching preview {import_id}: {e}")
            return False

    @staticmethod
    def get_preview(import_id: str) -> Optional[ImportPreviewData]:
        """
        Atomically retrieve and delete import preview data (idempotence).

        Uses Redis pipeline to ensure GET + DEL in same cycle.
        If second request arrives milliseconds later, returns None
        and API returns HTTP 410 (Gone).

        Args:
            import_id: Unique import session ID

        Returns:
            ImportPreviewData instance or None if not found/already retrieved
        """
        try:
            json_str = get_import_preview(import_id)

            if json_str is None:
                logger.warning(f"Import preview not found or already retrieved: {import_id}")
                return None

            preview_data = ImportPreviewData.from_redis_json(json_str)
            logger.info(f"Retrieved import preview: {import_id}")
            return preview_data
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error retrieving preview {import_id}: {e}")
            return None

    @staticmethod
    def preview_exists(import_id: str) -> bool:
        """
        Check if import preview exists in cache.

        Args:
            import_id: Unique import session ID

        Returns:
            True if preview exists and hasn't been retrieved yet
        """
        try:
            return cache_exists(import_id, prefix="import")
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error checking preview existence for {import_id}: {e}")
            return False

    @staticmethod
    def delete_preview(import_id: str) -> bool:
        """
        Explicitly delete import preview (cleanup).

        Args:
            import_id: Unique import session ID

        Returns:
            True if deleted
        """
        try:
            result = delete_import_preview(import_id)
            if result:
                logger.info(f"Deleted import preview: {import_id}")
            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error deleting preview {import_id}: {e}")
            return False


class CacheService:
    """
    Generic caching service with TTL and business logic.
    """

    @staticmethod
    def set_session_cache(session_id: str, session_data: Dict[str, Any], ttl: Optional[int] = None) -> bool:
        """
        Cache session data.

        Args:
            session_id: Session ObjectId as string
            session_data: Dictionary of session data
            ttl: Time to live (defaults to 5 minutes)

        Returns:
            True if cached
        """
        try:
            if ttl is None:
                ttl = settings.REDIS_SESSION_CACHE_TTL

            json_str = json.dumps(session_data, default=str)
            result = cache_set(session_id, json_str, ttl=ttl, prefix="session")

            if result:
                logger.debug(f"Cached session: {session_id} ({ttl}s)")
            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error caching session {session_id}: {e}")
            return False

    @staticmethod
    def get_session_cache(session_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached session data.

        Args:
            session_id: Session ObjectId as string

        Returns:
            Dictionary of session data or None if not cached
        """
        try:
            json_str = cache_get(session_id, prefix="session")
            if json_str:
                return json.loads(json_str)
            return None
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error retrieving session cache {session_id}: {e}")
            return None

    @staticmethod
    def invalidate_session_cache(session_id: str) -> bool:
        """
        Remove session from cache.

        Args:
            session_id: Session ObjectId as string

        Returns:
            True if deleted
        """
        try:
            result = cache_delete(session_id, prefix="session")
            if result:
                logger.debug(f"Invalidated session cache: {session_id}")
            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error invalidating session cache {session_id}: {e}")
            return False

    @staticmethod
    def set_group_cache(group_id: str, group_data: Dict[str, Any], ttl: Optional[int] = None) -> bool:
        """
        Cache group data.

        Args:
            group_id: Group ObjectId as string
            group_data: Dictionary of group data
            ttl: Time to live (defaults to 5 minutes)

        Returns:
            True if cached
        """
        try:
            if ttl is None:
                ttl = settings.REDIS_GROUP_CACHE_TTL

            json_str = json.dumps(group_data, default=str)
            result = cache_set(group_id, json_str, ttl=ttl, prefix="group")

            if result:
                logger.debug(f"Cached group: {group_id} ({ttl}s)")
            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error caching group {group_id}: {e}")
            return False

    @staticmethod
    def get_group_cache(group_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached group data.

        Args:
            group_id: Group ObjectId as string

        Returns:
            Dictionary of group data or None if not cached
        """
        try:
            json_str = cache_get(group_id, prefix="group")
            if json_str:
                return json.loads(json_str)
            return None
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error retrieving group cache {group_id}: {e}")
            return None

    @staticmethod
    def invalidate_group_cache(group_id: str) -> bool:
        """
        Remove group from cache.

        Args:
            group_id: Group ObjectId as string

        Returns:
            True if deleted
        """
        try:
            result = cache_delete(group_id, prefix="group")
            if result:
                logger.debug(f"Invalidated group cache: {group_id}")
            return result
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error invalidating group cache {group_id}: {e}")
            return False


class RedisHealthService:
    """Health check and diagnostics for Redis"""

    @staticmethod
    def health_check() -> bool:
        """
        Check Redis health.

        Returns:
            True if Redis is accessible
        """
        return redis_health_check()

    @staticmethod
    def get_info() -> Dict[str, Any]:
        """
        Get Redis server info.

        Returns:
            Dictionary with Redis server stats
        """
        try:
            client = get_redis()
            info = client.info()
            return {
                "status": "ok",
                "version": info.get("redis_version"),
                "uptime_seconds": info.get("uptime_in_seconds"),
                "connected_clients": info.get("connected_clients"),
                "used_memory_mb": info.get("used_memory") / (1024 * 1024) if info.get("used_memory") else 0,
                "keyspace": info.get("keyspace_hits") or 0,
            }
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error getting info: {e}")
            return {"status": "error", "error": str(e)}

    @staticmethod
    def get_stats() -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dictionary with cache stats
        """
        try:
            client = get_redis()
            info = client.info()
            return {
                "total_keys": client.dbsize(),
                "hits": info.get("keyspace_hits", 0),
                "misses": info.get("keyspace_misses", 0),
                "evicted_keys": info.get("evicted_keys", 0),
                "memory_mb": (info.get("used_memory", 0) / (1024 * 1024)) if info.get("used_memory") else 0,
            }
        except (redis.exceptions.RedisError, ConnectionError) as e:
            logger.error(f"Redis error getting stats: {e}")
            return {"error": str(e)}
