"""
Test to verify model_allocation is correctly stored and retrieved in sessions.
This tests the full flow: create session with models -> fetch session -> verify models stored.
"""

from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST


def _convert_to_objectid(doc_id):
    """Helper to convert string ID to ObjectId for doc tracking."""
    if isinstance(doc_id, str):
        try:
            return ObjectId(doc_id)
        except Exception:  # noqa: BLE001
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
        print(f"\n[OK] Selected {len(selected_model_ids)} models: {selected_model_ids}")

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

        print("\n[OK] Creating session with payload:")
        print(f"  - model_allocation: {payload['model_allocation']}")

        create_response = client.post("/sessions/create_session", json=payload, headers=headers)

        print(f"\n[OK] Create response status: {create_response.status_code}")
        assert create_response.status_code in [200, 201], f"Failed to create session: {create_response.text}"

        created_session = create_response.json()
        session_id = created_session.get("id") or created_session.get("_id")

        print(f"[OK] Created session ID: {session_id}")
        print(f"[OK] model_allocation in create response: {created_session.get('model_allocation')}")

        # Track for cleanup: convert string ID to ObjectId
        doc_tracker.track("sessions", _convert_to_objectid(session_id))

        # FETCH: Get the session back
        fetch_response = client.get(f"/sessions/get/{session_id}", headers=headers)
        print(f"\n[OK] Fetch response status: {fetch_response.status_code}")
        assert fetch_response.status_code == 200, f"Failed to fetch session: {fetch_response.text}"

        fetched_session = fetch_response.json()
        stored_models = fetched_session.get("model_allocation", [])

        print(f"\n[OK] model_allocation in fetched session: {stored_models}")
        print(f"  Type: {type(stored_models)}")
        print(f"  Length: {len(stored_models) if isinstance(stored_models, list) else 'N/A'}")

        # VERIFY: model_allocation matches what was sent
        assert isinstance(stored_models, list), f"model_allocation should be a list, got {type(stored_models)}"
        assert len(stored_models) == len(selected_model_ids), \
            f"Expected {len(selected_model_ids)} models, got {len(stored_models)}"
        assert set(stored_models) == set(selected_model_ids), \
            f"Model IDs don't match. Expected {selected_model_ids}, got {stored_models}"

        print(f"\n[OK] SUCCESS: Session created with model_allocation {selected_model_ids}")
        print(f"[SUCCESS] SUCCESS: Fetched session has model_allocation {stored_models}")
        print("[SUCCESS] SUCCESS: Values match exactly")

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

        print("\n[OK] Creating session WITHOUT model_allocation field")

        create_response = client.post("/sessions/create_session", json=payload, headers=headers)
        assert create_response.status_code in [200, 201]

        created_session = create_response.json()
        session_id = created_session.get("id") or created_session.get("_id")
        print(f"[OK] Created session ID: {session_id}")
        print(f"[OK] model_allocation in create response: {created_session.get('model_allocation')}")

        # Track for cleanup: convert string ID to ObjectId
        doc_tracker.track("sessions", _convert_to_objectid(session_id))

        # FETCH: Get the session back
        fetch_response = client.get(f"/sessions/get/{session_id}", headers=headers)
        assert fetch_response.status_code == 200

        fetched_session = fetch_response.json()
        stored_models = fetched_session.get("model_allocation", [])

        print(f"[OK] model_allocation in fetched session: {stored_models}")

        # VERIFY: model_allocation defaults to empty list
        assert isinstance(stored_models, list), f"model_allocation should be a list, got {type(stored_models)}"
        assert stored_models == [], f"Expected empty list, got {stored_models}"

        print("\n[SUCCESS] SUCCESS: Session without model_allocation defaults to []")
