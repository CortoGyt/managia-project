"""
Cache layer tests for preferences feature.
Tests Redis caching of allowed models.
"""

import pytest
from app.core.cache import cache


@pytest.mark.preferences
class TestPreferencesCache:
    """Test suite for preference cache operations."""

    def test_cache_set_and_get(self, test_org_id):
        """Test setting and retrieving from cache."""
        models = ["mistral", "gemini", "dall-e-3"]

        cache.set_allowed_models(test_org_id, models)
        result = cache.get_allowed_models(test_org_id)

        assert result == models

    def test_cache_miss_returns_none(self, test_org_id):
        """Test cache miss returns None."""
        cache.invalidate(test_org_id)
        result = cache.get_allowed_models(test_org_id)

        assert result is None

    def test_cache_invalidate(self, test_org_id):
        """Test cache invalidation."""
        models = ["mistral", "gemini"]
        cache.set_allowed_models(test_org_id, models)

        # Verify it's cached
        assert cache.get_allowed_models(test_org_id) == models

        # Invalidate
        cache.invalidate(test_org_id)
        assert cache.get_allowed_models(test_org_id) is None

    def test_cache_with_empty_models_list(self, test_org_id):
        """Test cache with empty models list."""
        models = []
        cache.set_allowed_models(test_org_id, models)
        result = cache.get_allowed_models(test_org_id)

        assert result == []
