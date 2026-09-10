"""
CRUD layer tests for preferences feature.
Tests database operations for preference documents.
"""

from datetime import datetime, timezone

import pytest

from fastApiProject.app.crud.preferences_crud import preferences_crud


@pytest.mark.preferences
class TestPreferencesCRUD:
    """Test suite for preference CRUD operations."""

    def test_create_preference(self, mongo_access, test_org_id):
        """Test creating a new preference document."""
        models = ["mistral-small", "gpt-4o-mini"]

        # Clean up first
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

        result = preferences_crud.create_or_update_preference(test_org_id, models)

        assert result is not None
        assert result["organism_id"] == str(test_org_id)
        assert result["allowed_models"] == models
        assert "created_at" in result
        assert "updated_at" in result

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

    def test_update_preference(self, mongo_access, test_org_id, doc_tracker):
        """Test updating an existing preference document."""
        # Create initial preference
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})
        initial_models = ["mistral"]
        pref_result = mongo_access.preference_collection.insert_one({
            "organism_id": test_org_id,
            "allowed_models": initial_models,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })
        doc_tracker.track("preference", pref_result.inserted_id)

        # Update preference
        updated_models = ["mistral-small", "gpt-4o-mini", "dall-e-3"]
        result = preferences_crud.create_or_update_preference(test_org_id, updated_models)

        assert result["allowed_models"] == updated_models

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

    def test_get_preference_nonexistent(self, mongo_access, test_org_id):
        """Test getting a preference that doesn't exist."""
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

        result = preferences_crud.get_preference(test_org_id)

        assert result is None

    @pytest.mark.asyncio
    async def test_get_allowed_models_with_defaults(self, mongo_access, test_org_id):
        """Test getting allowed models returns defaults if not found."""
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

        # Should return defaults from config
        result = await preferences_crud.get_allowed_models_for_org(test_org_id)

        assert result is not None
        assert isinstance(result, list)
        assert len(result) > 0
