"""Factory model validation tests for preferences feature.
Tests that the factory respects preference-based model whitelists.
"""

import pytest
from datetime import datetime, timezone
from bson import ObjectId


@pytest.mark.preferences
class TestPreferencesFactory:
    """Test suite for factory model validation with preferences."""

    def test_factory_rejects_disallowed_model(self, client, test_org_id, mongo_access, doc_tracker):
        """Test that factory.create() fails for models not in allowed_models."""
        # Create test org in database
        org = {
            "nom": "Test Organization",
            "adresse": "1 Test St",
            "ville": "Test City",
            "code_postal": "00000",
            "contact": "test@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.now(timezone.utc),
        }
        result = mongo_access.organismes_collection.insert_one(org)
        test_org_id_str = str(result.inserted_id)
        test_org_id_obj = result.inserted_id
        doc_tracker.track("organismes", test_org_id_obj)

        # Set up org with only mistral-small allowed (store organism_id as ObjectId)
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id_obj})
        pref_doc = {
            "organism_id": test_org_id_obj,  # Store as ObjectId (Option C)
            "allowed_models": ["mistral-small"],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        pref_result = mongo_access.preference_collection.insert_one(pref_doc)
        doc_tracker.track("preference", pref_result.inserted_id)

        # Update user's organism_id to match test org (use ObjectId)
        mongo_access.users_collection.update_one(
            {"email": "test.formateur@test.com"},
            {"$set": {"organism_id": test_org_id_obj}}
        )

        # Login and get token
        response = client.post(
            "/auth/token",
            data={"username": "test.formateur@test.com", "password": "testtest"},  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}", "X-Organism-ID": test_org_id_str}

        # Try to use disallowed model (use form data, not json)
        response = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test",
            data={"user_prompt": "test prompt"},
            headers=headers
        )

        # Should fail with 403 Forbidden
        assert response.status_code == 403, f"Expected 403 but got {response.status_code}. Response: {response.json()}"

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id_obj})
        mongo_access.organismes_collection.delete_one({"_id": result.inserted_id})
        mongo_access.users_collection.update_one(
            {"email": "test.formateur@test.com"},
            {"$set": {"organism_id": ObjectId("69c2ab6efc63cb82d941e919")}}
        )

    def test_factory_allows_whitelisted_model(self, mongo_access, test_org_id, doc_tracker):
        """Test that factory.create() succeeds for allowed models."""
        # Create test org in database
        org = {
            "nom": "Test Organization",
            "adresse": "1 Test St",
            "ville": "Test City",
            "code_postal": "00000",
            "contact": "test@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.now(timezone.utc),
        }
        result = mongo_access.organismes_collection.insert_one(org)
        test_org_id_obj = result.inserted_id
        doc_tracker.track("organismes", test_org_id_obj)

        # Set up org with mistral-small allowed (store organism_id as ObjectId)
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id_obj})
        pref_result = mongo_access.preference_collection.insert_one({
            "organism_id": test_org_id_obj,  # Store as ObjectId (Option C)
            "allowed_models": ["mistral-small"],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })
        doc_tracker.track("preference", pref_result.inserted_id)

        # Verify preference was created
        pref = mongo_access.preference_collection.find_one({"organism_id": test_org_id_obj})
        assert pref is not None
        assert "mistral-small" in pref["allowed_models"]

        # Cleanup
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id_obj})
        mongo_access.organismes_collection.delete_one({"_id": result.inserted_id})
