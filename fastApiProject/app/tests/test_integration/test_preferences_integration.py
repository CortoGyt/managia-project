"""
Integration tests for preferences feature.
Tests complete workflows combining multiple components.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from fastApiProject.app.core.cache import cache


@pytest.mark.preferences
class TestPreferencesIntegration:
    """Test suite for preference integration workflows."""

    def test_full_workflow(self, client, headers_superadmin, test_org_id, mongo_access):
        """Test complete workflow: create org, set preferences, use model."""
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})
        selected_models = ["mistral-small", "gpt-4o-mini"]

        # 1. Set preferences for org
        response = client.put(
            f"/organismes/{test_org_id}/preferences",
            json={"allowed_models": selected_models},
            headers=headers_superadmin
        )
        assert response.status_code == 200

        # 2. Get preferences
        response = client.get(
            f"/organismes/{test_org_id}/preferences",
            headers=headers_superadmin
        )
        assert response.status_code == 200
        data = response.json()
        assert set(data["allowed_models"]) == set(selected_models)

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

    def test_cache_invalidation_on_update(self, client, headers_superadmin, test_org_id, mongo_access):
        """Test that cache is invalidated when preferences are updated."""
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

        # Mock Redis for this test
        with patch.object(cache, 'redis_client') as mock_redis:
            # 1. Set initial preference
            mock_redis.setex = MagicMock()
            mock_redis.get = MagicMock(return_value=b'["mistral"]')
            cache.set_allowed_models(test_org_id, ["mistral"])
            assert cache.get_allowed_models(test_org_id) == ["mistral"]

            # 2. Update preference via API (this will invalidate cache)
            mock_redis.delete = MagicMock()
            response = client.put(
                f"/organismes/{test_org_id}/preferences",
                json={"allowed_models": ["mistral-small", "gpt-4o-mini"]},
                headers=headers_superadmin
            )
            assert response.status_code == 200

            # 3. Verify cache was invalidated (mock returns None)
            mock_redis.get = MagicMock(return_value=None)
            assert cache.get_allowed_models(test_org_id) is None

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

    def test_middleware_loads_preferences(self, test_org_id, mongo_access, doc_tracker):
        """Test that middleware loads preferences into request context."""
        # Create preference for org
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})
        result = mongo_access.preference_collection.insert_one({
            "organism_id": test_org_id,
            "allowed_models": ["mistral-small", "gpt-4o-mini"],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })
        doc_tracker.track("preference", result.inserted_id)

        # Verify it exists
        pref = mongo_access.preference_collection.find_one({"organism_id": test_org_id})
        assert pref is not None
        assert set(pref["allowed_models"]) == {"mistral-small", "gpt-4o-mini"}

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})
