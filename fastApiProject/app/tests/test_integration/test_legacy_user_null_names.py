"""
Test legacy users with null prenom and nom fields.
Verifies that users with null names are not silently dropped from responses.
"""
from datetime import datetime, timezone

from bson import ObjectId


def test_legacy_user_with_null_prenom_nom_no_break(client, mongo_access, headers_superadmin, doc_tracker):
    """
    Test: A legacy user with prenom: null and nom: null doesn't break API.

    Verifies that:
    - A document with prenom: null and nom: null can be inserted (no validation error)
    - UserDisplay/serialize_user_response handles null names gracefully
    - GET endpoint returns 200 with prenom: null, nom: null in response
    - User appears in /users/ list response (not silently dropped)

    Uses a dedicated test-only document with valid matricule (to isolate from matricule work).
    """
    # Create test organisation
    org = {
        "nom": "LegacyNullNamesTest Org",
        "adresse": "4 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "NULLNM",
        "created_at": datetime.now(timezone.utc)
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res_org.inserted_id)
    doc_tracker.track('organismes', res_org.inserted_id)
    print(f"[OK] Created test org: {org_id}")

    # Create a legacy user document with null prenom and nom (simulating pre-feature data)
    # Include a valid matricule (to isolate this test from matricule work)
    legacy_user_doc = {
        "email": "legacy.null.names@example.com",
        "prenom": None,  # NULL (not missing, explicitly null)
        "nom": None,     # NULL (not missing, explicitly null)
        "organism_id": ObjectId(org_id),
        "roles": ["Formateur"],
        "matricule": "NULLNM-NN-001",  # Valid matricule
        "hashed_password": "PENDING",  # pragma: allowlist secret
        "is_active": True,
        "is_configured": False,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc)
    }

    # Insert directly into MongoDB (bypassing API to simulate legacy data)
    result = mongo_access.users_collection.insert_one(legacy_user_doc)
    legacy_user_id = result.inserted_id
    doc_tracker.track('users', legacy_user_id)
    print(f"[OK] Created legacy user document with null prenom and nom: {legacy_user_id}")

    # Test 1: Verify document inserted successfully (no validation error)
    db_user = mongo_access.users_collection.find_one({"_id": legacy_user_id})
    assert db_user is not None, "Legacy user should exist in database"
    assert db_user["prenom"] is None, "Document should have prenom: null"
    assert db_user["nom"] is None, "Document should have nom: null"
    assert db_user["matricule"] == "NULLNM-NN-001", "Document should have valid matricule"
    print("[OK] Database confirms: prenom and nom are null, matricule is valid")

    # Test 2: UserDisplay/serialize_user_response handles null names gracefully
    from app.api.endpoints.users import serialize_user_response
    from app.models.users_model import UserDisplay

    # Attempt to create a UserDisplay object from the DB document
    try:
        user_display = UserDisplay(**db_user)
        print("[OK] UserDisplay created successfully from legacy document (null prenom/nom)")
    except Exception as e:  # noqa: BLE001
        raise AssertionError(f"UserDisplay failed to handle null prenom/nom: {e}")

    # Serialize it to dict
    user_display_dict = serialize_user_response(user_display)
    print("[OK] serialize_user_response executed without error")

    # Verify prenom and nom are None in serialized response
    assert "prenom" in user_display_dict, "Response should include prenom field"
    assert user_display_dict["prenom"] is None, f"prenom should be null, got {user_display_dict['prenom']}"
    assert "nom" in user_display_dict, "Response should include nom field"
    assert user_display_dict["nom"] is None, f"nom should be null, got {user_display_dict['nom']}"
    print("[OK] Serialized response includes prenom: null, nom: null")

    # Test 3: GET endpoint returns 200 with null names
    response = client.get(
        f"/users/management/user/{legacy_user_doc['email']}",
        headers=headers_superadmin
    )
    assert response.status_code == 200, f"GET endpoint failed with {response.status_code}: {response.text}"
    response_json = response.json()
    print("[OK] GET endpoint returned HTTP 200")

    assert "prenom" in response_json, "Response should include prenom field"
    assert response_json["prenom"] is None, f"prenom should be null in API response, got {response_json['prenom']}"
    assert "nom" in response_json, "Response should include nom field"
    assert response_json["nom"] is None, f"nom should be null in API response, got {response_json['nom']}"
    assert response_json["matricule"] == "NULLNM-NN-001", "matricule should be present"
    print("[OK] API response includes prenom: null, nom: null, matricule: NULLNM-NN-001")

    # Test 4: User appears in /users/management/accessible list response (not silently dropped)
    list_response = client.get(
        "/users/management/accessible",
        headers=headers_superadmin
    )
    assert list_response.status_code == 200, f"User list endpoint failed with {list_response.status_code}"
    list_data = list_response.json()
    assert isinstance(list_data, list), f"Expected list response, got {type(list_data)}"
    print("[OK] User list endpoint returned HTTP 200")

    # Find the legacy user in the list response
    legacy_in_list = any(u["email"] == legacy_user_doc["email"] for u in list_data)
    assert legacy_in_list, f"Legacy user {legacy_user_doc['email']} not found in list response"
    print("[OK] Legacy user found in list response")

    # Verify the user's null fields appear correctly in the list
    legacy_in_response = next((u for u in list_data if u["email"] == legacy_user_doc["email"]), None)
    assert legacy_in_response is not None, "Legacy user should be in list response"
    assert legacy_in_response["prenom"] is None, f"prenom should be null in list, got {legacy_in_response['prenom']}"
    assert legacy_in_response["nom"] is None, f"nom should be null in list, got {legacy_in_response['nom']}"
    assert legacy_in_response["matricule"] == "NULLNM-NN-001", "matricule should be correct"
    print("[OK] Legacy user confirmed in list response with prenom: null, nom: null")

    print("\n[OK][OK][OK] TEST PASSED: Legacy user with null prenom/nom doesn't break UserDisplay or endpoints")
