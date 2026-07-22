"""
Test to verify model_allocation is correctly stored and retrieved in sessions.
This tests the full flow: create session with models -> fetch session -> verify models stored.
"""

import pytest
from datetime import datetime, timezone, timedelta
from bson import ObjectId
from fastApiProject.app.tests.conftest import ID_ORG_TEST, ID_GROUPE_TEST


def _convert_to_objectid(doc_id):
    """Helper to convert string ID to ObjectId for doc tracking."""
    if isinstance(doc_id, str):
        try:
            return ObjectId(doc_id)
        except Exception:
            return doc_id
    return doc_id


@pytest.mark.sessions
class TestSessionModelAllocation:
    """Test model_allocation field in session creation and retrieval."""

    def test_create_session_with_model_allocation_and_fetch(
        self, client, login_tokens, doc_tracker, mongo_access
    ):
        """
        Test: Create a session with model_allocation, then fetch it back.
        Expected: session_allocation should contain the selected model IDs.
        """
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Get formateur ID from database
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        # Get available models (real models from the database)
        available_models = list(mongo_access.models_config_collection.find({}).limit(2))

        if not available_models:
            pytest.skip("No models available in database for this test")

        # Extract 1-2 model IDs
        selected_model_ids = [str(model["_id"]) for model in available_models[:2]]
        print(f"\n✓ Selected {len(selected_model_ids)} models: {selected_model_ids}")

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # CREATE: Session with model_allocation
        payload = {
            "session_name": f"Test Session with Models {datetime.now().isoformat()}",
            "description": "Testing model_allocation persistence",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST),
            "model_allocation": selected_model_ids,  # ← The key part: include models
        }

        print(f"\n✓ Creating session with payload:")
        print(f"  - model_allocation: {payload['model_allocation']}")

        create_response = client.post("/sessions/create_session", json=payload, headers=headers)

        print(f"\n✓ Create response status: {create_response.status_code}")
        assert create_response.status_code in [200, 201], f"Failed to create session: {create_response.text}"

        created_session = create_response.json()
        session_id = created_session.get("id") or created_session.get("_id")

        print(f"✓ Created session ID: {session_id}")
        print(f"✓ model_allocation in create response: {created_session.get('model_allocation')}")

        # Track for cleanup: convert string ID to ObjectId
        doc_tracker.track("sessions", _convert_to_objectid(session_id))

        # FETCH: Get the session back
        fetch_response = client.get(f"/sessions/get/{session_id}", headers=headers)
        print(f"\n✓ Fetch response status: {fetch_response.status_code}")
        assert fetch_response.status_code == 200, f"Failed to fetch session: {fetch_response.text}"

        fetched_session = fetch_response.json()
        stored_models = fetched_session.get("model_allocation", [])

        print(f"\n✓ model_allocation in fetched session: {stored_models}")
        print(f"  Type: {type(stored_models)}")
        print(f"  Length: {len(stored_models) if isinstance(stored_models, list) else 'N/A'}")

        # VERIFY: model_allocation matches what was sent
        assert isinstance(stored_models, list), f"model_allocation should be a list, got {type(stored_models)}"
        assert len(stored_models) == len(selected_model_ids), \
            f"Expected {len(selected_model_ids)} models, got {len(stored_models)}"
        assert set(stored_models) == set(selected_model_ids), \
            f"Model IDs don't match. Expected {selected_model_ids}, got {stored_models}"

        print(f"\n✅ SUCCESS: Session created with model_allocation {selected_model_ids}")
        print(f"✅ SUCCESS: Fetched session has model_allocation {stored_models}")
        print(f"✅ SUCCESS: Values match exactly")

    def test_create_session_without_model_allocation_defaults_to_empty_list(
        self, client, login_tokens, doc_tracker, mongo_access
    ):
        """
        Test: Create a session WITHOUT model_allocation field.
        Expected: model_allocation should default to [] (empty list).
        """
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Get formateur ID from database
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # CREATE: Session WITHOUT model_allocation field
        payload = {
            "session_name": f"Test Session No Models {datetime.now().isoformat()}",
            "description": "Testing model_allocation default (empty list)",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ID_GROUPE_TEST),
            # NOTE: model_allocation intentionally omitted
        }

        print(f"\n✓ Creating session WITHOUT model_allocation field")

        create_response = client.post("/sessions/create_session", json=payload, headers=headers)
        assert create_response.status_code in [200, 201]

        created_session = create_response.json()
        session_id = created_session.get("id") or created_session.get("_id")
        print(f"✓ Created session ID: {session_id}")
        print(f"✓ model_allocation in create response: {created_session.get('model_allocation')}")

        # Track for cleanup: convert string ID to ObjectId
        doc_tracker.track("sessions", _convert_to_objectid(session_id))

        # FETCH: Get the session back
        fetch_response = client.get(f"/sessions/get/{session_id}", headers=headers)
        assert fetch_response.status_code == 200

        fetched_session = fetch_response.json()
        stored_models = fetched_session.get("model_allocation", [])

        print(f"✓ model_allocation in fetched session: {stored_models}")

        # VERIFY: model_allocation defaults to empty list
        assert isinstance(stored_models, list), f"model_allocation should be a list, got {type(stored_models)}"
        assert stored_models == [], f"Expected empty list, got {stored_models}"

        print(f"\n✅ SUCCESS: Session without model_allocation defaults to []")

    def test_admin_session_org_scoped_to_own_organization(
        self, client, login_tokens, doc_tracker, mongo_access
    ):
        """
        Test: Admin creates a session — organization_id should be forced to their own org.
        Expected: Admin cannot create sessions in other orgs (backend enforces org-scoping).
        """
        headers = {"Authorization": f"Bearer {login_tokens['admin']}"}

        # Get admin user to know their organization_id
        admin_user = mongo_access.users_db.find_one({"email": "test.admin@test.com"})
        admin_org_id = str(admin_user["organism_id"]) if admin_user else None
        assert admin_org_id, "Admin user must have an organism_id"

        print(f"\n✓ Admin organism_id (own org): {admin_org_id}")

        # Get formateur ID from database
        formateur_user = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
        formateur_id = str(formateur_user["_id"]) if formateur_user else "test-formateur-id"

        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        # ATTEMPT: Admin tries to create session with WRONG organization_id
        # (trying to use ID_ORG_TEST which is not their org)
        payload = {
            "session_name": f"Admin Session Org Test {datetime.now().isoformat()}",
            "description": "Testing Admin org-scoping",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "formateur_id": formateur_id,
            "organization_id": str(ID_ORG_TEST),  # ← Attempting to use a different org
            "group_id": str(ID_GROUPE_TEST),
        }

        print(f"\n✓ Admin attempts to create session with organization_id: {str(ID_ORG_TEST)}")
        print(f"  (their own org is: {admin_org_id})")

        create_response = client.post("/sessions/create_session", json=payload, headers=headers)

        print(f"✓ Create response status: {create_response.status_code}")

        # Should succeed (201 or 200) — backend accepts the request but forces org
        assert create_response.status_code in [200, 201], f"Failed to create session: {create_response.text}"

        created_session = create_response.json()
        session_id = created_session.get("id") or created_session.get("_id")
        returned_org_id = created_session.get("organization_id")

        print(f"✓ Created session ID: {session_id}")
        print(f"✓ Returned organization_id from API: {returned_org_id}")

        doc_tracker.track("sessions", _convert_to_objectid(session_id))

        # VERIFY: Backend forced organization_id to Admin's own org
        assert returned_org_id == admin_org_id, \
            f"Backend should force Admin's organization_id to their own org. " \
            f"Expected {admin_org_id}, got {returned_org_id}"

        print(f"\n✅ SUCCESS: Admin's organization_id was forced to their own org ({admin_org_id})")
        print(f"✅ SUCCESS: Backend correctly enforces org-scoping for Admin role")
