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
