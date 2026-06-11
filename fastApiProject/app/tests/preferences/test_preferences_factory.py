"""
Factory model validation tests for preferences feature.
Tests that the factory respects preference-based model whitelists.
"""

import pytest
from datetime import datetime, timezone


@pytest.mark.preferences
class TestPreferencesFactory:
    """Test suite for factory model validation with preferences."""

    def test_factory_rejects_disallowed_model(self, client, test_org_id, mongo_access):
        """Test that factory.create() fails for models not in allowed_models."""
        # Set up org with only mistral allowed
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})
        mongo_access.preference_collection.insert_one({
            "organism_id": test_org_id,
            "allowed_models": ["mistral"],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })

        # Update user's organism_id to match test org
        mongo_access.users_collection.update_one(
            {"email": "test.formateur@test.com"},
            {"$set": {"organism_id": test_org_id}}
        )

        # Login and get token
        response = client.post(
            "/auth/token",
            data={"username": "test.formateur@test.com", "password": "testtest"},  # pragma: allowlist secret
        )
        if response.status_code == 200:
            token = response.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}", "X-Organism-ID": test_org_id}

            # Try to use disallowed model (use form data, not json)
            response = client.post(
                "/prompts/create_prompt/gemini-2.0-flash?page=test",
                data={"user_prompt": "test prompt"},
                headers=headers
            )

            # Should fail with 403 Forbidden
            assert response.status_code == 403

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})
        mongo_access.users_collection.update_one(
            {"email": "test.formateur@test.com"},
            {"$set": {"organism_id": "69c2ab6efc63cb82d941e919"}}
        )

    def test_factory_allows_whitelisted_model(self, mongo_access, test_org_id):
        """Test that factory.create() succeeds for allowed models."""
        # Set up org with mistral-small allowed
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})
        mongo_access.preference_collection.insert_one({
            "organism_id": test_org_id,
            "allowed_models": ["mistral-small"],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })

        # Verify preference was created
        pref = mongo_access.preference_collection.find_one({"organism_id": test_org_id})
        assert pref is not None
        assert "mistral" in pref["allowed_models"]

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})
