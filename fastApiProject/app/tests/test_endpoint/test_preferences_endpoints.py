"""
API endpoint tests for preferences feature.
Tests GET and PUT endpoints for preference management.
"""

from datetime import datetime, timezone

import pytest

from fastApiProject.app.core.cache import cache


@pytest.mark.preferences
class TestPreferencesEndpoints:
    """Test suite for preference API endpoints."""

    def test_get_preferences_not_authenticated(self, client, test_org_id):
        """Test GET preferences without authentication."""
        response = client.get(f"/organismes/{test_org_id}/preferences")

        assert response.status_code == 401

    def test_get_preferences_as_superadmin(self, client, headers_superadmin, test_org_id, mongo_access, doc_tracker):
        """Test GET preferences as superadmin."""
        # Clean up
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

        # Create a preference
        result = mongo_access.preference_collection.insert_one({
            "organism_id": test_org_id,
            "allowed_models": ["mistral-small", "gpt-4o-mini"],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })
        doc_tracker.track("preference", result.inserted_id)

        response = client.get(
            f"/organismes/{test_org_id}/preferences",
            headers=headers_superadmin
        )

        assert response.status_code == 200
        data = response.json()
        assert data["organism_id"] == str(test_org_id)
        assert "allowed_models" in data

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

    def test_get_preferences_returns_defaults(self, client, headers_superadmin, test_org_id, mongo_access):
        """Test GET preferences returns defaults if no preference exists."""
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

        response = client.get(
            f"/organismes/{test_org_id}/preferences",
            headers=headers_superadmin
        )

        assert response.status_code == 200
        data = response.json()
        assert data["organism_id"] == str(test_org_id)
        assert "allowed_models" in data

    def test_put_preferences_as_superadmin(self, client, headers_superadmin, test_org_id, mongo_access):
        """Test PUT preferences as superadmin."""
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

        new_models = ["mistral-small", "dall-e-3"]
        response = client.put(
            f"/organismes/{test_org_id}/preferences",
            json={"allowed_models": new_models},
            headers=headers_superadmin
        )

        assert response.status_code == 200
        data = response.json()
        assert data["allowed_models"] == new_models

        # Verify cache was invalidated
        cache_result = cache.get_allowed_models(test_org_id)
        assert cache_result is None

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

    def test_put_preferences_invalid_model(self, client, headers_superadmin, test_org_id):
        """Test PUT preferences with invalid model ID."""
        response = client.put(
            f"/organismes/{test_org_id}/preferences",
            json={"allowed_models": ["invalid-model-xyz"]},
            headers=headers_superadmin
        )

        # Should reject invalid model
        assert response.status_code in [400, 422]

    def test_put_preferences_as_non_admin(self, client, formateur_headers, test_org_id):
        """Test PUT preferences as non-admin user (should fail)."""
        if not formateur_headers or "Authorization" not in formateur_headers:
            pytest.skip("Formateur headers not available")

        response = client.put(
            f"/organismes/{test_org_id}/preferences",
            json={"allowed_models": ["mistral"]},
            headers=formateur_headers
        )

        assert response.status_code == 403
