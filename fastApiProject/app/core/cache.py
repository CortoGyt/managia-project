import redis
import json
import os
from typing import List, Optional
from fastApiProject.app.core.logger import get_logger

logger = get_logger(__name__)


class PreferenceCache:
    """Redis-based cache for model preferences per organization."""

    def __init__(self):
        self.redis_client = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", 6379)),
            decode_responses=True
        )
        self.ttl = 600  # 10 minutes

    def get_allowed_models(self, org_id: str) -> Optional[List[str]]:
        """Get from cache. Returns None on miss or error."""
        try:
            cached = self.redis_client.get(f"prefs:{org_id}")
            if cached:
                return json.loads(cached)
        except redis.ConnectionError:
            logger.warning(f"Redis connection failed for org {org_id}")
        except json.JSONDecodeError:
            logger.error(f"Cache corruption for org {org_id}")
        return None

    def set_allowed_models(self, org_id: str, models: List[str]) -> None:
        """Set in cache with TTL. Fail gracefully if Redis down."""
        try:
            self.redis_client.set(
                f"prefs:{org_id}",
                json.dumps(models),
                ex=self.ttl
            )
        except redis.ConnectionError:
            logger.warning(f"Could not cache prefs for org {org_id}. Proceeding without cache.")
            pass  # Still proceed, DB will be hit next time

    def invalidate(self, org_id: str) -> None:
        """Manual invalidate (for cache-busting on preference updates)."""
        try:
            self.redis_client.delete(f"prefs:{org_id}")
            logger.info(f"Cache invalidated for org {org_id}")
        except redis.ConnectionError:
            logger.warning(f"Could not invalidate cache for org {org_id}")
            pass


# Singleton instance
cache = PreferenceCache()
