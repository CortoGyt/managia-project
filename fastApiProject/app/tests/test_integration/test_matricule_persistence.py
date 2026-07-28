"""
Test matricule field persistence and null-handling.
"""
import pytest
from datetime import datetime
from bson import ObjectId


def test_new_user_creation_persists_matricule(client, mongo_access, headers_superadmin, doc_tracker):
    """
    Test: New user creation persists matricule on the document.

    Verifies that when a user is created via UserCRUD.create_user(), the matricule
    field is generated and persisted in the database document.
    """
    # Create test organisation
    org = {
        "nom": "MatriculePersistTest Org",
        "adresse": "1 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "MATPRS",
        "created_at": datetime.utcnow()
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res_org.inserted_id)
    doc_tracker.track('organismes', res_org.inserted_id)

    # Create a new user via the management endpoint
    test_email = "matricule.test.user@example.com"
    mongo_access.users_collection.delete_many({"email": test_email})

    user_data = {
        "email": test_email,
        "prenom": "Marcel",
        "nom": "Ula",
        "organism_id": org_id,
        "roles": ["Formateur"],
        "password": "SecurePass123!"  # pragma: allowlist secret
    }

    response = client.post(
        "/users/management/create",
        headers=headers_superadmin,
        json=user_data
    )
    assert response.status_code == 201, f"Failed to create user: {response.text}"
    resp_json = response.json()

    # Verify matricule is in API response
    assert "matricule" in resp_json, "Response missing matricule field"
    returned_matricule = resp_json["matricule"]
    assert returned_matricule is not None, "Returned matricule is None"
    assert isinstance(returned_matricule, str), f"Matricule should be string, got {type(returned_matricule)}"
    assert returned_matricule.startswith("MATPRS-"), f"Matricule should start with MATPRS- prefix, got {returned_matricule}"
    print(f"✓ API response includes matricule: {returned_matricule}")

    # Query database directly to verify matricule persisted
    user_from_db = mongo_access.users_collection.find_one({"email": test_email})
    assert user_from_db is not None, "User not found in database"
    doc_tracker.track('users', user_from_db['_id'])

    assert "matricule" in user_from_db, "Database document missing matricule field"
    db_matricule = user_from_db["matricule"]
    assert db_matricule is not None, "Database matricule is None"
    assert isinstance(db_matricule, str), f"Database matricule should be string, got {type(db_matricule)}"
    print(f"✓ Database document persisted matricule: {db_matricule}")

    # Verify API response matricule matches database
    assert returned_matricule == db_matricule, f"Mismatch: API returned {returned_matricule}, DB has {db_matricule}"
    print(f"✓ API response matricule matches database matricule")

    print(f"\n✓✓✓ TEST PASSED: New user creation persists matricule on document")


def test_unique_index_rejects_duplicate_matricule(client, mongo_access, headers_superadmin, doc_tracker):
    """
    Test: Unique index rejects a duplicate matricule value.

    Verifies that the sparse unique index on matricule field prevents duplicate values.
    Attempts to insert a second document with a matricule that already exists,
    and confirms MongoDB raises an E11000 duplicate key error.
    """
    # Create test organisation
    org = {
        "nom": "DuplicateMatriculeTest Org",
        "adresse": "2 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "DUPMAT",
        "created_at": datetime.utcnow()
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res_org.inserted_id)
    doc_tracker.track('organismes', res_org.inserted_id)

    # Create first user via API (generates unique matricule)
    test_email_1 = "duplicate.test.user1@example.com"
    mongo_access.users_collection.delete_many({"email": test_email_1})

    user_data_1 = {
        "email": test_email_1,
        "prenom": "Test",
        "nom": "User1",
        "organism_id": org_id,
        "roles": ["Formateur"],
        "password": "SecurePass123!"  # pragma: allowlist secret
    }

    response_1 = client.post(
        "/users/management/create",
        headers=headers_superadmin,
        json=user_data_1
    )
    assert response_1.status_code == 201, f"Failed to create first user: {response_1.text}"
    first_user_matricule = response_1.json()["matricule"]

    # Track the first user for cleanup
    first_user_db = mongo_access.users_collection.find_one({"email": test_email_1})
    assert first_user_db is not None, "First user should exist in database after creation"
    doc_tracker.track('users', first_user_db['_id'])
    print(f"✓ First user created with matricule: {first_user_matricule}")

    # Now attempt to directly insert a document with the SAME matricule value
    # This bypasses the API generation logic and directly violates the unique index
    duplicate_user = {
        "email": "duplicate.test.user2@example.com",
        "prenom": "Test",
        "nom": "User2",
        "organism_id": ObjectId(org_id),
        "roles": ["Formateur"],
        "matricule": first_user_matricule,  # DUPLICATE MATRICULE
        "password_hash": "fake_hash",  # pragma: allowlist secret
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }

    # Attempt direct insert that should trigger E11000
    print(f"✓ Attempting to insert duplicate matricule: {first_user_matricule}")
    from pymongo.errors import DuplicateKeyError
    try:
        result = mongo_access.users_collection.insert_one(duplicate_user)
        # If we reach here, the insert succeeded (should not happen)
        doc_tracker.track('users', result.inserted_id)
        raise AssertionError("Duplicate matricule was inserted without error - index not working!")
    except DuplicateKeyError as e:
        # This is the expected error
        error_msg = str(e)
        print(f"✓ Caught DuplicateKeyError as expected")
        print(f"\n=== RAW EXCEPTION OUTPUT ===")
        print(f"{e.__class__.__name__}: {error_msg}")
        print(f"=== END RAW EXCEPTION OUTPUT ===\n")

        # Verify error mentions the matricule field
        assert "matricule" in error_msg, f"Error should mention matricule field: {error_msg}"
        assert "E11000" in error_msg or "duplicate" in error_msg.lower(), f"Error should be a duplicate key error: {error_msg}"
        print(f"✓ Error correctly identifies matricule as the duplicate field")

    print(f"\n✓✓✓ TEST PASSED: Unique index correctly rejects duplicate matricule")


def test_legacy_user_without_matricule_no_break(client, mongo_access, headers_superadmin, doc_tracker):
    """
    Test: A legacy user without matricule field doesn't break anything.

    Verifies that:
    - A document with missing matricule field can coexist (sparse index allows it)
    - UserDisplay/serialize_user_response handles missing matricule gracefully
    - GET endpoint returns 200 with matricule: null in response
    - No collision with the unique index

    Uses a dedicated test-only document (not touching real legacy records).
    """
    # Create test organisation
    org = {
        "nom": "LegacyNullMatriculeTest Org",
        "adresse": "3 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "LEGACYNULL",
        "created_at": datetime.utcnow()
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res_org.inserted_id)
    doc_tracker.track('organismes', res_org.inserted_id)

    # Create a legacy user document WITHOUT matricule field (simulating pre-feature data)
    # Note: not matricule: null, but the key doesn't exist at all
    legacy_user_doc = {
        "email": "legacy.test.user@example.com",
        "prenom": "Legacy",
        "nom": "User",
        "organism_id": ObjectId(org_id),
        "roles": ["Formateur"],
        "hashed_password": "PENDING",  # pragma: allowlist secret
        "is_active": True,
        "is_configured": False,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
        # NOTE: NO matricule field at all — simulating legacy document
    }

    # Insert directly into MongoDB (bypassing API to simulate legacy data)
    result = mongo_access.users_collection.insert_one(legacy_user_doc)
    legacy_user_id = result.inserted_id
    doc_tracker.track('users', legacy_user_id)
    print(f"✓ Created legacy user document without matricule field: {legacy_user_id}")

    # Test 1: Sparse index doesn't collide with missing matricule
    # (If we can insert without error, sparse index is working correctly)
    print(f"✓ Document inserted successfully - sparse index permits missing matricule field")

    # Test 2: Query database to confirm no matricule field exists
    db_user = mongo_access.users_collection.find_one({"_id": legacy_user_id})
    assert db_user is not None, "Legacy user should exist in database"
    assert "matricule" not in db_user, "Document should NOT have matricule key at all"
    print(f"✓ Database confirms: no matricule field in legacy document")

    # Test 3: UserDisplay/serialize_user_response handles missing matricule gracefully
    from app.models.users_model import UserDisplay
    from app.api.endpoints.users import serialize_user_response

    # Attempt to create a UserDisplay object from the DB document
    # This tests that the Pydantic model can handle missing matricule field
    try:
        user_display = UserDisplay(**db_user)
        print(f"✓ UserDisplay created successfully from legacy document (no matricule field)")
    except Exception as e:
        raise AssertionError(f"UserDisplay failed to handle missing matricule: {e}")

    # Serialize it to dict
    user_display_dict = serialize_user_response(user_display)
    print(f"✓ serialize_user_response executed without error")

    # Verify matricule is None in serialized response
    assert "matricule" in user_display_dict, "Response should include matricule key"
    assert user_display_dict["matricule"] is None, f"Matricule should be null, got {user_display_dict['matricule']}"
    print(f"✓ Serialized response includes matricule: null")

    # Test 4: GET endpoint returns 200 with matricule: null
    response = client.get(
        f"/users/by-email?email={legacy_user_doc['email']}",
        headers=headers_superadmin
    )
    assert response.status_code == 200, f"GET endpoint failed with {response.status_code}: {response.text}"
    response_json = response.json()
    print(f"✓ GET endpoint returned HTTP 200")

    assert "matricule" in response_json, "Response should include matricule field"
    assert response_json["matricule"] is None, f"Matricule should be null in API response, got {response_json['matricule']}"
    print(f"✓ API response includes matricule: null")

    # Test 5: Verify no error when listing users (which may include this legacy user)
    # This tests the scenario where a user list contains both new users with matricules
    # and legacy users without
    list_response = client.get(
        "/users/",
        headers=headers_superadmin
    )
    assert list_response.status_code == 200, f"User list endpoint failed with {list_response.status_code}"

    # Verify legacy user appears in the list response
    list_data = list_response.json()
    assert isinstance(list_data, list), f"Expected list response, got {type(list_data)}"
    legacy_in_list = any(u["email"] == legacy_user_doc["email"] for u in list_data)
    assert legacy_in_list, f"Legacy user {legacy_user_doc['email']} not found in list response"
    print(f"✓ User list endpoint returned HTTP 200 (includes legacy user in response)")

    # Find our legacy user in the response and verify matricule is null
    legacy_in_response = next((u for u in list_data if u["email"] == legacy_user_doc["email"]), None)
    assert legacy_in_response is not None, "Legacy user should be in list response"
    assert legacy_in_response["matricule"] is None, f"Legacy user matricule should be null, got {legacy_in_response['matricule']}"
    print(f"✓ Legacy user confirmed in list response with matricule: null")

    print(f"\n✓✓✓ TEST PASSED: Legacy user without matricule doesn't break UserDisplay or endpoints")
