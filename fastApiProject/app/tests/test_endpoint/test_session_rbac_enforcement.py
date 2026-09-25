from datetime import datetime, timedelta, timezone

import pytest

from fastApiProject.app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST


@pytest.mark.sessions
class TestSessionRBACEnforcement:
    """Tests for RBAC enforcement on session CRUD operations (403 Forbidden cases)."""

    def test_formateur_cannot_create_session_directly(self, client, login_tokens, mongo_access):
        """Verify Formateur is rejected when trying to create a session directly (must use template clone)."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        payload = {
            "session_name": "Direct Create Attempt",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # EXPECTED: 403 Forbidden (Formateur must use template clone)
        assert response.status_code == 403
        assert "cloner" in response.json()["detail"].lower()

    def test_admin_forced_to_own_org_on_create(self, client, login_tokens, mongo_access, doc_tracker):
        """Verify Admin is forced to create sessions in their own org only."""
        headers = {"Authorization": f"Bearer {login_tokens['admin']}"}
        admin_user = mongo_access.users_db.find_one({"email": "test.admin@test.com"})
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})

        admin_org_id = str(admin_user["organism_id"]) if admin_user else str(ID_ORG_TEST)
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        payload = {
            "session_name": "Admin Create Test",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),  # Client sends org ID
            "group_id": str(ID_GROUPE_TEST)
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # EXPECTED: 201 Created (successful, but forced to admin's org)
        assert response.status_code == 201
        data = response.json()
        session_id = data.get("id") or data.get("_id")
        doc_tracker.track("sessions", session_id)

        # VERIFY: session was created in admin's org (not the requested org)
        assert data["organization_id"] == admin_org_id

    def test_admin_cannot_update_cross_org_session(self, client, login_tokens, mongo_access, doc_tracker):
        """Verify Admin cannot update sessions from a different organization."""
        from bson import ObjectId

        # Setup: Create a session in a DIFFERENT org with SuperAdmin
        # Use a fake org ID that's not the admin's org
        fake_other_org_id = str(ObjectId())

        superadmin_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # Create session with fake other org (SuperAdmin can do this)
        create_response = client.post("/sessions/create_session", json={
            "session_name": "Cross-Org Test",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": fake_other_org_id,
            "group_id": str(ID_GROUPE_TEST)
        }, headers=superadmin_headers)

        assert create_response.status_code == 201
        session_id = create_response.json().get("id") or create_response.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Try to update as admin from different org
        admin_headers = {"Authorization": f"Bearer {login_tokens['admin']}"}
        update_response = client.put(f"/sessions/update/{session_id}", json={
            "description": "Hacked"
        }, headers=admin_headers)

        # EXPECTED: 403 Forbidden (Admin can't access other orgs' sessions)
        assert update_response.status_code == 403
        assert "propre organisme" in update_response.json()["detail"]

    def test_admin_cannot_delete_cross_org_session(self, client, login_tokens, mongo_access, doc_tracker):
        """Verify Admin cannot delete sessions from a different organization."""
        from bson import ObjectId

        # Setup: Create a session in a DIFFERENT org with SuperAdmin
        # Use a fake org ID that's not the admin's org
        fake_other_org_id = str(ObjectId())

        superadmin_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        create_response = client.post("/sessions/create_session", json={
            "session_name": "Delete Cross-Org Test",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": fake_other_org_id,
            "group_id": str(ID_GROUPE_TEST)
        }, headers=superadmin_headers)

        assert create_response.status_code == 201
        session_id = create_response.json().get("id") or create_response.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Try to delete as admin from different org
        admin_headers = {"Authorization": f"Bearer {login_tokens['admin']}"}
        delete_response = client.delete(f"/sessions/delete/{session_id}", headers=admin_headers)

        # EXPECTED: 403 Forbidden
        assert delete_response.status_code == 403
        assert "propre organisme" in delete_response.json()["detail"]

    def test_formateur_cannot_update_other_formaturs_session(self, client, login_tokens, mongo_access, doc_tracker):
        """Verify Formateur cannot update sessions assigned to a different formateur."""
        # Setup: Create a session as superadmin assigned to formateur A
        superadmin_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        create_response = client.post("/sessions/create_session", json={
            "session_name": "Formateur A Session",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }, headers=superadmin_headers)

        assert create_response.status_code == 201
        session_id = create_response.json().get("id") or create_response.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Now try to update as formateur2 (who is not assigned to this session)
        formateur2_headers = {"Authorization": f"Bearer {login_tokens.get('formateur2', login_tokens['formateur'])}"}

        # If formateur2 exists, they should get 403. If not, skip.
        if login_tokens.get('formateur2'):
            update_response = client.put(f"/sessions/update/{session_id}", json={
                "description": "Hacked by formateur2"
            }, headers=formateur2_headers)

            # EXPECTED: 403 Forbidden
            assert update_response.status_code == 403
            assert "propres sessions" in update_response.json()["detail"]

    def test_formateur_cannot_delete_other_formaturs_session(self, client, login_tokens, mongo_access, doc_tracker):
        """Verify Formateur cannot delete sessions assigned to a different formateur."""
        # Setup: Create a session as superadmin assigned to formateur A
        superadmin_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        create_response = client.post("/sessions/create_session", json={
            "session_name": "Delete Formateur Session",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }, headers=superadmin_headers)

        assert create_response.status_code == 201
        session_id = create_response.json().get("id") or create_response.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Now try to delete as formateur2
        formateur2_headers = {"Authorization": f"Bearer {login_tokens.get('formateur2', login_tokens['formateur'])}"}

        if login_tokens.get('formateur2'):
            delete_response = client.delete(f"/sessions/delete/{session_id}", headers=formateur2_headers)

            # EXPECTED: 403 Forbidden
            assert delete_response.status_code == 403
            assert "propres sessions" in delete_response.json()["detail"]

    def test_superadmin_can_create_any_org_session(self, client, login_tokens, mongo_access, doc_tracker):
        """Verify SuperAdmin can create sessions in any org without restriction."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        payload = {
            "session_name": "SuperAdmin Create",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # EXPECTED: 201 Created (no org-scoping restriction)
        assert response.status_code == 201
        session_id = response.json().get("id") or response.json().get("_id")
        doc_tracker.track("sessions", session_id)
        assert response.json()["organization_id"] == str(ID_ORG_TEST)

    def test_superadmin_can_update_any_org_session(self, client, login_tokens, mongo_access, doc_tracker):
        """Verify SuperAdmin can update any org's sessions without restriction."""
        # Setup: Create session as superadmin
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        create_response = client.post("/sessions/create_session", json={
            "session_name": "SuperAdmin Update Test",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST)
        }, headers=headers)

        assert create_response.status_code == 201
        session_id = create_response.json().get("id") or create_response.json().get("_id")
        doc_tracker.track("sessions", session_id)

        # Update as superadmin (should succeed without org-scoping restriction)
        update_response = client.put(f"/sessions/update/{session_id}", json={
            "description": "Updated by SuperAdmin"
        }, headers=headers)

        assert update_response.status_code == 200
        assert update_response.json()["description"] == "Updated by SuperAdmin"
