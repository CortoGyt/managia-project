import pytest
from datetime import datetime, timezone, timedelta
from bson import ObjectId
from fastApiProject.app.tests.conftest import ID_ORG_TEST, ID_GROUPE_TEST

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
            "model_allocation": ["gpt-4", "claude-3-sonnet"]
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
        assert set(data["model_ids"]) >= {"gpt-4", "claude-3-sonnet"}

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
