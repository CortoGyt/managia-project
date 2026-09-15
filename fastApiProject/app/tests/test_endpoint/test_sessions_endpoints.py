from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST


@pytest.mark.sessions
class TestSessionManagement:
    """Tests for the session lifecycle: scheduling, listing, and modification."""

    def test_create_session_success(self, client, login_tokens, doc_tracker, mongo_access):
        """Verify a session can be created by SuperAdmin."""
        # Use SuperAdmin to create session (Formateur must use template clone endpoint)
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        # Get formateur ID from database
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        payload = {
            "session_name": "AI Workshop 2026",
            "description": "Learning FastAPI and LLMs",
            "formateur_name": "John Doe",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        assert response.status_code in [200, 201]
        data = response.json()
        session_id = data.get("id") or data.get("_id")

        assert session_id is not None
        doc_tracker.track("sessions", session_id)
        assert data["session_name"] == "AI Workshop 2026"

    def test_get_session_lifecycle(self, client, login_tokens, doc_tracker, mongo_access):
        """Integration test for Get, Update, and Delete on a specific session."""
        # Use SuperAdmin to create (Formateur must use template clone endpoint)
        create_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        # Use Formateur for read/update/delete on their assigned session
        formateur_headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}

        # Get formateur ID from database
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # 1. SETUP: Create the session (as SuperAdmin, assigned to formateur)
        setup_res = client.post("/sessions/create_session", json={
            "session_name": "Lifecycle Test",
            "formateur_name": "Tester",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }, headers=create_headers)

        assert setup_res.status_code in [200, 201]
        session_id = setup_res.json().get("id") or setup_res.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # 2. READ (Formateur can read their assigned session)
        get_res = client.get(f"/sessions/get/{session_id}", headers=formateur_headers)
        assert get_res.status_code == 200
        assert get_res.json()["session_name"] == "Lifecycle Test"

        # 3. UPDATE (Formateur can update their assigned session)
        update_res = client.put(f"/sessions/update/{session_id}",
                                json={"description": "Updated Description"},
                                headers=formateur_headers)
        assert update_res.status_code in [200, 204]

        # 4. DELETE (Formateur can delete their assigned session)
        del_res = client.delete(f"/sessions/delete/{session_id}", headers=formateur_headers)
        assert del_res.status_code in [200, 204]

    def test_create_session_invalid_input(self, client, login_tokens):
        """Verify validation errors for bad dates or missing auth."""
        # No Auth
        res_no_auth = client.post("/sessions/create_session", data={"session_name": "Ghost"})
        assert res_no_auth.status_code in [401, 403]

        # Bad Date
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        res_bad_date = client.post("/sessions/create_session", data={
            "session_name": "Bad Date",
            "start_time": "yesterday-at-noon"
        }, headers=headers)
        assert res_bad_date.status_code in [400, 422]

    def test_get_all_sessions(self, client, login_tokens):
        """Verify the list endpoint works and returns a collection."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        response = client.get("/sessions/all_session/", headers=headers)

        assert response.status_code == 200
        assert isinstance(response.json(), list)


@pytest.mark.sessions
class TestModelRightsEndpoint:
    """Tests for the GET /sessions/model-rights endpoint."""

    def test_get_model_rights_valid_user(self, client, login_tokens, doc_tracker, mongo_access):
        """Verify model rights are resolved correctly for a user with overlapping sessions."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Get user ID
        user_doc = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        user_id = str(user_doc["_id"])
        formateur_id = str(user_doc["_id"])

        # Ensure the user is in the group's members list
        mongo_access.group_db.update_one(
            {"_id": ID_GROUPE_TEST},
            {"$addToSet": {"membres": user_id}}
        )

        # Create a session with specific model allocation
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        create_payload = {
            "session_name": "Model Rights Test Session",
            "formateur_name": "Test Formateur",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST),
            "model_allocation": ["gpt-4o-mini", "mistral-small"]
        }

        create_res = client.post("/sessions/create_session", json=create_payload, headers=headers)
        assert create_res.status_code in [200, 201]
        session_id = create_res.json().get("id") or create_res.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Query model rights at the timestamp where the session overlaps (without timezone for URL encoding)
        query_timestamp = (start + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%S")
        response = client.get(
            f"/sessions/model-rights?user_id={user_id}&timestamp={query_timestamp}",
            headers=headers
        )

        assert response.status_code == 200
        data = response.json()
        assert "model_ids" in data
        assert isinstance(data["model_ids"], list)
        # Should include the models from the session where user is in the group
        assert set(data["model_ids"]) >= {"gpt-4o-mini", "mistral-small"}

    def test_get_model_rights_nonexistent_user(self, client, login_tokens):
        """Verify model rights endpoint handles nonexistent user gracefully."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Use a fake ObjectId that doesn't exist
        fake_user_id = str(ObjectId())

        response = client.get(
            f"/sessions/model-rights?user_id={fake_user_id}",
            headers=headers
        )

        # Should return 200 with empty list (no sessions found for this user)
        assert response.status_code == 200
        data = response.json()
        assert "model_ids" in data
        assert data["model_ids"] == []

    def test_get_model_rights_no_auth(self, client):
        """Verify /model-rights returns 401 without authentication token."""
        user_id = str(ObjectId())

        response = client.get(f"/sessions/model-rights?user_id={user_id}")

        assert response.status_code == 401

    def test_available_models_grouped_response(self, client, login_tokens, doc_tracker, mongo_access):
        """Verify /available-models returns correctly grouped response for authenticated user with resolved rights."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Get user ID
        user_doc = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        user_id = str(user_doc["_id"])
        formateur_id = str(user_doc["_id"])

        # Ensure the user is in the group's members list
        mongo_access.group_db.update_one(
            {"_id": ID_GROUPE_TEST},
            {"$addToSet": {"membres": user_id}}
        )

        # Create a session with specific model allocation (one per type)
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # Get actual model IDs from database (test setup requires these models to exist)
        text_model = mongo_access.models_config_collection.find_one({"model_id": "gpt-4o-mini"})
        assert text_model is not None, "Test fixture requires gpt-4o-mini to exist in models_config"

        image_model = mongo_access.models_config_collection.find_one({"model_id": "dall-e-3"})
        assert image_model is not None, "Test fixture requires dall-e-3 to exist in models_config"

        video_model = mongo_access.models_config_collection.find_one({"model_id": "amazon-nova-reel-1-0"})
        assert video_model is not None, "Test fixture requires amazon-nova-reel-1-0 to exist in models_config"

        create_payload = {
            "session_name": "Available Models Test Session",
            "formateur_name": "Test Formateur",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST),
            "model_allocation": [text_model["model_id"], image_model["model_id"], video_model["model_id"]]
        }

        create_res = client.post("/sessions/create_session", json=create_payload, headers=headers)
        assert create_res.status_code in [200, 201]
        session_id = create_res.json().get("id") or create_res.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Query available models at a timestamp within the session (use current_user's token)
        formateur_headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        query_timestamp = (start + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%S")
        response = client.get(
            f"/sessions/available-models?timestamp={query_timestamp}",
            headers=formateur_headers
        )

        assert response.status_code == 200
        data = response.json()

        # Assert precise grouping: all three types present, each with exactly one model
        assert isinstance(data, dict)
        assert "text" in data, "Expected 'text' type in response"
        assert "image" in data, "Expected 'image' type in response"
        assert "video" in data, "Expected 'video' type in response"

        # Verify each type has exactly one model
        assert len(data["text"]) == 1, f"Expected 1 text model, got {len(data['text'])}"
        assert len(data["image"]) == 1, f"Expected 1 image model, got {len(data['image'])}"
        assert len(data["video"]) == 1, f"Expected 1 video model, got {len(data['video'])}"

        # Verify the correct models are in each type
        assert data["text"][0]["model_id"] == "gpt-4o-mini", f"Expected gpt-4o-mini in text, got {data['text'][0]['model_id']}"
        assert data["image"][0]["model_id"] == "dall-e-3", f"Expected dall-e-3 in image, got {data['image'][0]['model_id']}"
        assert data["video"][0]["model_id"] == "amazon-nova-reel-1-0", f"Expected amazon-nova-reel-1-0 in video, got {data['video'][0]['model_id']}"

        # Verify display_name exists for each
        assert "display_name" in data["text"][0]
        assert "display_name" in data["image"][0]
        assert "display_name" in data["video"][0]

    def test_available_models_empty_rights(self, client, login_tokens):
        """Verify /available-models returns 200 with empty dict when user has no resolved rights."""
        formateur_headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}

        # Query at a timestamp where no sessions overlap (far future)
        future_timestamp = (datetime.now(timezone.utc) + timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%S")
        response = client.get(
            f"/sessions/available-models?timestamp={future_timestamp}",
            headers=formateur_headers
        )

        assert response.status_code == 200
        data = response.json()
        assert data == {}

    def test_available_models_no_auth(self, client):
        """Verify /available-models returns 401 without authentication token."""
        response = client.get("/sessions/available-models")

        assert response.status_code == 401

    def test_available_models_ignores_foreign_user_id(self, client, login_tokens, doc_tracker, mongo_access):
        """Verify /available-models cannot be manipulated via user_id param to access unauthorized sessions.

        Proves the endpoint ignores user_id by:
        1. Creating user2 NOT in the group (so user1 can't access their sessions)
        2. Creating a session with models for user2
        3. Authenticating as user1 (who is in the group with models)
        4. Attempting to pass user2's ID as query parameter
        5. Asserting response is user1's models, not user2's (proving param can't bypass authorization)
        """
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # User 1: formateur (in the group)
        user1_doc = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        user1_id = str(user1_doc["_id"])

        # Ensure user1 is in the group
        mongo_access.group_db.update_one(
            {"_id": ID_GROUPE_TEST},
            {"$addToSet": {"membres": user1_id}}
        )

        # Create session for user1 with specific models
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # Get actual model IDs from database (test setup requires at least one text model to exist)
        text_model = mongo_access.models_config_collection.find_one({"model_id": "gpt-4o-mini"})
        assert text_model is not None, "Test fixture requires gpt-4o-mini to exist in models_config"

        session1_payload = {
            "session_name": "User1 Group Session",
            "formateur_name": "Formateur",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": user1_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST),
            "model_allocation": [text_model["model_id"]]  # Only text models for user1
        }

        create_res1 = client.post("/sessions/create_session", json=session1_payload, headers=headers)
        assert create_res1.status_code in [200, 201]
        session1_id = create_res1.json().get("id") or create_res1.json().get("_id")
        doc_tracker.track("sessions", session1_id)

        # User 2: Create a second user NOT in the group (unauthorized)
        from fastApiProject.app.core.security import hash_password
        user2_id_obj = ObjectId()
        user2_email = f"test.user2.{ObjectId()}@test.com"
        user2_doc = {
            "_id": user2_id_obj,
            "email": user2_email,
            "password": hash_password("test_password_123"),
            "prenom": "User",
            "nom": "Two",
            "role": "etudiant",
            "organism_id": ID_ORG_TEST,
            "is_active": True
        }
        result = mongo_access.users_db.insert_one(user2_doc)
        user2_id = str(result.inserted_id)
        doc_tracker.track("users", user2_id)

        # IMPORTANT: Do NOT add user2 to the group (so they're unauthorized)

        # Create a SEPARATE group for user2
        separate_group_id = ObjectId()
        mongo_access.group_db.insert_one({
            "_id": separate_group_id,
            "organization_id": ID_ORG_TEST,
            "membres": [user2_id],
            "nom": "User2 Only Group"
        })
        doc_tracker.track("group", str(separate_group_id))

        # Create session for user2 in THEIR group with DIFFERENT models
        # Get actual model IDs for user2 (image + video, no text)
        image_model = mongo_access.models_config_collection.find_one({"model_id": "dall-e-3"})
        assert image_model is not None, "Test fixture requires dall-e-3 to exist in models_config"

        video_model = mongo_access.models_config_collection.find_one({"model_id": "amazon-nova-reel-1-0"})
        assert video_model is not None, "Test fixture requires amazon-nova-reel-1-0 to exist in models_config"

        session2_payload = {
            "session_name": "User2 Separate Session",
            "formateur_name": "Formateur",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": user1_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(separate_group_id),  # Different group!
            "model_allocation": [image_model["model_id"], video_model["model_id"]]  # Image and video (NOT text)
        }

        create_res2 = client.post("/sessions/create_session", json=session2_payload, headers=headers)
        assert create_res2.status_code in [200, 201]
        session2_id = create_res2.json().get("id") or create_res2.json().get("_id")
        doc_tracker.track("sessions", session2_id)

        # Now test: Authenticate as user1, try to pass user2's ID as query param
        user1_headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        query_timestamp = (start + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%S")

        # Query with user2's ID as parameter (endpoint should ignore it)
        response = client.get(
            f"/sessions/available-models?timestamp={query_timestamp}&user_id={user2_id}",
            headers=user1_headers
        )

        assert response.status_code == 200
        data = response.json()

        # The response MUST be user1's models (gpt-4o-mini, mistral-small = text only)
        # NOT user2's models (dall-e-3, amazon-nova-reel-1-0 = image and video in separate group)
        # This proves the user_id parameter cannot be used to bypass group authorization

        # User1 should have text models
        assert "text" in data, "User1 should have text models from their group session"
        text_models = [m["model_id"] for m in data["text"]]
        assert "gpt-4o-mini" in text_models or "mistral-small" in text_models, \
            f"Expected user1's text models, got {text_models}"

        # User1 should NOT have user2's models (dall-e-3, amazon-nova-reel-1-0)
        # They're in a separate group that user1 doesn't belong to
        assert "dall-e-3" not in str(data), \
            f"Should not contain user2's image model (different group): {data}"
        assert "amazon-nova-reel-1-0" not in str(data), \
            f"Should not contain user2's video model (different group): {data}"
