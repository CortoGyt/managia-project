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
