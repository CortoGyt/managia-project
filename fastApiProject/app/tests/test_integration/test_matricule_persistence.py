"""
Test matricule field persistence and null-handling.
"""
from datetime import datetime, timezone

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
        "created_at": datetime.now(timezone.utc)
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
    print(f"[OK] API response includes matricule: {returned_matricule}")

    # Query database directly to verify matricule persisted
    user_from_db = mongo_access.users_collection.find_one({"email": test_email})
    assert user_from_db is not None, "User not found in database"
    doc_tracker.track('users', user_from_db['_id'])

    assert "matricule" in user_from_db, "Database document missing matricule field"
    db_matricule = user_from_db["matricule"]
    assert db_matricule is not None, "Database matricule is None"
    assert isinstance(db_matricule, str), f"Database matricule should be string, got {type(db_matricule)}"
    print(f"[OK] Database document persisted matricule: {db_matricule}")

    # Verify API response matricule matches database
    assert returned_matricule == db_matricule, f"Mismatch: API returned {returned_matricule}, DB has {db_matricule}"
    print("[OK] API response matricule matches database matricule")

    print("\n[OK] TEST PASSED: New user creation persists matricule on document")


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
        "created_at": datetime.now(timezone.utc)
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
    print(f"[OK] First user created with matricule: {first_user_matricule}")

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
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc)
    }

    # Attempt direct insert that should trigger E11000
    print(f"[OK] Attempting to insert duplicate matricule: {first_user_matricule}")
    from pymongo.errors import DuplicateKeyError
    try:
        result = mongo_access.users_collection.insert_one(duplicate_user)
        # If we reach here, the insert succeeded (should not happen)
        doc_tracker.track('users', result.inserted_id)
        raise AssertionError("Duplicate matricule was inserted without error - index not working!")
    except DuplicateKeyError as e:
        # This is the expected error
        error_msg = str(e)
        print("[OK] Caught DuplicateKeyError as expected")
        print("\n=== RAW EXCEPTION OUTPUT ===")
        print(f"{e.__class__.__name__}: {error_msg}")
        print("=== END RAW EXCEPTION OUTPUT ===\n")

        # Verify error mentions the matricule field
        assert "matricule" in error_msg, f"Error should mention matricule field: {error_msg}"
        assert "E11000" in error_msg or "duplicate" in error_msg.lower(), f"Error should be a duplicate key error: {error_msg}"
        print("[OK] Error correctly identifies matricule as the duplicate field")

    print("\n[OK] TEST PASSED: Unique index correctly rejects duplicate matricule")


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
        "created_at": datetime.now(timezone.utc)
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
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc)
        # NOTE: NO matricule field at all   simulating legacy document
    }

    # Insert directly into MongoDB (bypassing API to simulate legacy data)
    result = mongo_access.users_collection.insert_one(legacy_user_doc)
    legacy_user_id = result.inserted_id
    doc_tracker.track('users', legacy_user_id)
    print(f"[OK] Created legacy user document without matricule field: {legacy_user_id}")

    # Test 1: Sparse index doesn't collide with missing matricule
    # (If we can insert without error, sparse index is working correctly)
    print("[OK] Document inserted successfully - sparse index permits missing matricule field")

    # Test 2: Query database to confirm no matricule field exists
    db_user = mongo_access.users_collection.find_one({"_id": legacy_user_id})
    assert db_user is not None, "Legacy user should exist in database"
    assert "matricule" not in db_user, "Document should NOT have matricule key at all"
    print("[OK] Database confirms: no matricule field in legacy document")

    # Test 3: UserDisplay/serialize_user_response handles missing matricule gracefully
    from app.api.endpoints.users import serialize_user_response
    from app.models.users_model import UserDisplay

    # Attempt to create a UserDisplay object from the DB document
    # This tests that the Pydantic model can handle missing matricule field
    try:
        user_display = UserDisplay(**db_user)
        print("[OK] UserDisplay created successfully from legacy document (no matricule field)")
    except Exception as e:  # noqa: BLE001
        raise AssertionError(f"UserDisplay failed to handle missing matricule: {e}")

    # Serialize it to dict
    user_display_dict = serialize_user_response(user_display)
    print("[OK] serialize_user_response executed without error")

    # Verify matricule is None in serialized response
    assert "matricule" in user_display_dict, "Response should include matricule key"
    assert user_display_dict["matricule"] is None, f"Matricule should be null, got {user_display_dict['matricule']}"
    print("[OK] Serialized response includes matricule: null")

    # Test 4: GET endpoint returns 200 with matricule: null
    response = client.get(
        f"/users/management/user/{legacy_user_doc['email']}",
        headers=headers_superadmin
    )
    assert response.status_code == 200, f"GET endpoint failed with {response.status_code}: {response.text}"
    response_json = response.json()
    print("[OK] GET endpoint returned HTTP 200")

    assert "matricule" in response_json, "Response should include matricule field"
    assert response_json["matricule"] is None, f"Matricule should be null in API response, got {response_json['matricule']}"
    print("[OK] API response includes matricule: null")

    # Test 5: Verify no error when listing users (which may include this legacy user)
    # This tests the scenario where a user list contains both new users with matricules
    # and legacy users without
    list_response = client.get(
        "/users/management/accessible",
        headers=headers_superadmin
    )
    assert list_response.status_code == 200, f"User list endpoint failed with {list_response.status_code}"

    # Verify legacy user appears in the list response
    list_data = list_response.json()
    assert isinstance(list_data, list), f"Expected list response, got {type(list_data)}"
    legacy_in_list = any(u["email"] == legacy_user_doc["email"] for u in list_data)
    assert legacy_in_list, f"Legacy user {legacy_user_doc['email']} not found in list response"
    print("[OK] User list endpoint returned HTTP 200 (includes legacy user in response)")

    # Find our legacy user in the response and verify matricule is null
    legacy_in_response = next((u for u in list_data if u["email"] == legacy_user_doc["email"]), None)
    assert legacy_in_response is not None, "Legacy user should be in list response"
    assert legacy_in_response["matricule"] is None, f"Legacy user matricule should be null, got {legacy_in_response['matricule']}"
    print("[OK] Legacy user confirmed in list response with matricule: null")

    print("\n[OK][OK][OK] TEST PASSED: Legacy user without matricule doesn't break UserDisplay or endpoints")


def test_duplicate_matricule_returns_409_conflict(mongo_access, doc_tracker, monkeypatch):
    """
    Test: DuplicateKeyError on matricule is caught and converted to 409 Conflict.

    Verifies that when a user creation attempts to insert a document with a duplicate
    matricule (unique index violation), the DuplicateKeyError is caught at the CRUD layer
    and converted to DuplicateResourceException with HTTP 409, not a raw 500 error.

    This tests the service layer directly since the atomic counter design prevents
    generating the same matricule twice in normal operation.
    """
    from app.core.exceptions import DuplicateResourceException
    from app.crud.users_crud import UserCRUD
    from app.models.users_model import UserCreate
    from fastapi import status

    # Create test organisation
    org = {
        "nom": "DuplicateMatriculeTest Org",
        "adresse": "1 Rue Test",
        "ville": "Testville",
        "code_postal": "00000",
        "contact": "contact@test.org",
        "org_code": "DUPMAT",
        "created_at": datetime.now(timezone.utc)
    }
    res_org = mongo_access.organismes_collection.insert_one(org)
    org_id = str(res_org.inserted_id)
    doc_tracker.track('organismes', res_org.inserted_id)
    print(f"[OK] Created test org: {org_id}")

    # Mock generate_matricule to always return the same value
    # This simulates a collision scenario (in production, the atomic counter prevents this)
    fixed_matricule = "DUPMAT-MC-999"
    monkeypatch.setattr(
        "app.crud.users_crud.generate_matricule",
        lambda org_code, prenom, nom: fixed_matricule
    )
    print(f"[OK] Mocked generate_matricule to return fixed value: {fixed_matricule}")

    # Create first user with the mocked matricule
    user_crud = UserCRUD()
    user1_data = UserCreate(
        email="duptest.user1@example.com",
        prenom="Duplicate",
        nom="Collision",
        organism_id=org_id,
        password="SecurePass123!"  # pragma: allowlist secret
    )
    result1 = user_crud.create_user(user1_data)
    doc_tracker.track('users', result1["_id"])
    assert result1["matricule"] == fixed_matricule, f"Expected matricule {fixed_matricule}, got {result1['matricule']}"
    print(f"[OK] Created first user with matricule: {fixed_matricule}")

    # Verify the document is in the database
    db_doc1 = mongo_access.users_collection.find_one({"email": "duptest.user1@example.com"})
    assert db_doc1 is not None, "First user should exist in database"
    assert db_doc1["matricule"] == fixed_matricule, "Database document should have the matricule"
    print(f"[OK] Verified first user persisted in database with matricule: {db_doc1['matricule']}")

    # Attempt to create second user with the same mocked matricule
    # This should trigger DuplicateKeyError from the unique index
    user2_data = UserCreate(
        email="duptest.user2@example.com",
        prenom="Different",
        nom="Person",
        organism_id=org_id,
        password="SecurePass123!"  # pragma: allowlist secret
    )

    # Catch the DuplicateResourceException and verify its properties
    exception_caught = None
    try:
        user_crud.create_user(user2_data)
        assert False, "Should have raised DuplicateResourceException for duplicate matricule"
    except DuplicateResourceException as e:
        exception_caught = e
        print("[OK] DuplicateResourceException caught as expected")

    # Verify the exception has the correct HTTP status code (409)
    assert exception_caught.status_code == status.HTTP_409_CONFLICT, \
        f"Expected status 409, got {exception_caught.status_code}"
    print("[OK] Exception status code is 409 Conflict")

    # Verify the user-facing message is specific to matricule (not generic)
    assert exception_caught.message == "Matricule already exists", \
        f"Expected message 'Matricule already exists', got '{exception_caught.message}'"
    print(f"[OK] User-facing message: '{exception_caught.message}'")

    # Verify the server-side log details include the actual matricule value
    assert fixed_matricule in exception_caught.log_details, \
        f"Log details should include matricule {fixed_matricule}, got: {exception_caught.log_details}"
    assert "duptest.user2@example.com" in exception_caught.log_details, \
        f"Log details should include email, got: {exception_caught.log_details}"
    print("[OK] Server-side log details include matricule and email for tracing")

    # Verify HTTPException conversion (what the API would return to client)
    http_exc = exception_caught.to_http_exception()
    assert http_exc.status_code == status.HTTP_409_CONFLICT, \
        f"HTTPException should have status 409, got {http_exc.status_code}"
    assert http_exc.detail == "Matricule already exists", \
        f"HTTPException detail should be 'Matricule already exists', got '{http_exc.detail}'"
    print("[OK] HTTPException conversion correct (status=409, detail='Matricule already exists')")

    # Verify second user was NOT created in database
    db_doc2 = mongo_access.users_collection.find_one({"email": "duptest.user2@example.com"})
    assert db_doc2 is None, "Second user should NOT exist in database (creation failed)"
    print("[OK] Verified second user was NOT persisted (creation correctly rejected)")

    print("\n[OK][OK][OK] TEST PASSED: Duplicate matricule returns 409 Conflict (not 500)")
