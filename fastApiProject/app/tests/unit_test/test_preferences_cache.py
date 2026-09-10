"""
Cache layer tests for preferences feature.
Tests Redis caching of allowed models.
"""

from unittest.mock import MagicMock, patch

import pytest

from fastApiProject.app.core.cache import cache


@pytest.mark.preferences
class TestPreferencesCache:
    """Test suite for preference cache operations."""

    def test_cache_set_and_get(self, test_org_id):
        """Test setting and retrieving from cache."""
        models = ["mistral-small", "gpt-4o-mini", "dall-e-3"]

        # Mock Redis to actually work
        with patch.object(cache, 'redis_client') as mock_redis:
            mock_redis.setex = MagicMock()
            mock_redis.get = MagicMock(return_value=b'["mistral-small", "gpt-4o-mini", "dall-e-3"]')

            cache.set_allowed_models(test_org_id, models)
            result = cache.get_allowed_models(test_org_id)

            assert result == models

    def test_cache_miss_returns_none(self, test_org_id):
        """Test cache miss returns None."""
        with patch.object(cache, 'redis_client') as mock_redis:
            mock_redis.get = MagicMock(return_value=None)
            cache.invalidate(test_org_id)
            result = cache.get_allowed_models(test_org_id)

            assert result is None

    def test_cache_invalidate(self, test_org_id):
        """Test cache invalidation."""
        models = ["mistral-small", "gpt-4o-mini"]

        with patch.object(cache, 'redis_client') as mock_redis:
            mock_redis.setex = MagicMock()
            mock_redis.get = MagicMock(return_value=b'["mistral-small", "gpt-4o-mini"]')
            mock_redis.delete = MagicMock()

            cache.set_allowed_models(test_org_id, models)

            # Verify it's cached
            assert cache.get_allowed_models(test_org_id) == models

            # Invalidate
            mock_redis.get = MagicMock(return_value=None)
            cache.invalidate(test_org_id)
            assert cache.get_allowed_models(test_org_id) is None

    def test_cache_with_empty_models_list(self, test_org_id):
        """Test cache with empty models list."""
        models = []

        with patch.object(cache, 'redis_client') as mock_redis:
            mock_redis.setex = MagicMock()
            mock_redis.get = MagicMock(return_value=b'[]')
            cache.set_allowed_models(test_org_id, models)
            result = cache.get_allowed_models(test_org_id)

            assert result == []
