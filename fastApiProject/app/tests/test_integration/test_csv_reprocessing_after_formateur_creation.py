"""
Test: Backend CSV Re-processing After Formateur Creation

Tests that the backend API correctly re-processes CSV files when formateurs are created.
This verifies the infrastructure that Phase 3 frontend re-validation relies on:
- When /api/users/import/process is called with the same CSV file after a formateur is created,
  the API should detect that the formateur now exists and update the missing formateurs list.

Backend behavior being tested (not frontend implementation):
1. Upload CSV with 2 missing formateurs → API returns missing list with 2
2. Create formateur via /api/users/management/create endpoint
3. Re-call /api/users/import/process with same CSV → API detects formateur now exists
4. Verify: missing list is updated (1 still missing or 0 if all created)

Note: Frontend Phase 3 just calls handleInitialUpload() which invokes this API endpoint.
This test validates that the endpoint works correctly for the re-validation workflow.
"""
import io
import json
from datetime import datetime
from bson import ObjectId
import pytest

# Match conftest constants
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ORG_ID_STRING = str(ID_ORG_TEST)  # "69c2ab6efc63cb82d941e919"


def test_phase3_revalidation_after_single_formateur_creation(authenticated_client, mongo_access, doc_tracker):
    """
    Backend CSV Re-processing: Partial Success

    Scenario (testing backend API behavior):
    1. Upload CSV with 2 missing formateurs via /api/users/import/process
    2. Verify API returns both as missing
    3. Create first formateur via /api/users/management/create
    4. Re-call /api/users/import/process with same CSV
    5. Verify API correctly detects first formateur now exists
    6. Verify only 1 formateur remains in missing list

    This tests that the backend properly re-validates when called repeatedly.
    Frontend Phase 3 calls this re-validation by invoking handleInitialUpload()
    after the modal closes.
    """

    # Test CSV with 2 missing formateurs
    csv_content = """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
ISEN-Phase3-01,MARTIN,Alice,alice.phase3@test.com,DUPONT,Jean,jean.dupont@test.com
ISEN-Phase3-01,MARTIN,Alice,alice.phase3@test.com,BERNARD,Marie,marie.bernard@test.com
ISEN-Phase3-02,DUBOIS,Bob,bob.phase3@test.com,THOMAS,Paul,paul.thomas@test.com"""

    formateur1_email = "alice.phase3@test.com"
    formateur2_email = "bob.phase3@test.com"

    # Clean up
    mongo_access.users_collection.delete_many(
        {"email": {"$in": [formateur1_email, formateur2_email, "jean.dupont@test.com", "marie.bernard@test.com", "paul.thomas@test.com"]}}
    )

    print("\n=== PHASE 3 TEST: Initial CSV upload ===")
    files = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    resp1 = authenticated_client.post("/api/users/import/process", files=files)

    assert resp1.status_code == 200
    data1 = resp1.json()

    # Should have formateurs_validation with missing formateurs
    assert "formateurs_validation" in data1
    assert "missing_formateurs" in data1["formateurs_validation"]
    missing_1 = data1["formateurs_validation"]["missing_formateurs"]
    assert len(missing_1) == 2, f"Should have 2 missing formateurs, got {len(missing_1)}"

    missing_emails_1 = {f["formateur_email"] for f in missing_1}
    assert formateur1_email in missing_emails_1
    assert formateur2_email in missing_emails_1

    print(f"[OK] Initial upload: {len(missing_1)} formateurs missing")
    print(f"  Missing: {missing_emails_1}")

    # === CREATE FIRST FORMATEUR ===
    print("\n=== PHASE 3 TEST: Create first formateur ===")
    create_formateur_data = {
        "email": formateur1_email,
        "nom": "Test",
        "prenom": "Formateur1",
        "roles": ["Formateur"],
        "is_active": True,
        "organism_id": ORG_ID_STRING
    }
    resp_create = authenticated_client.post(
        "/api/users/management/create",
        json=create_formateur_data
    )
    assert resp_create.status_code == 201, f"Failed to create formateur: {resp_create.text}"
    print(f"[OK] Created formateur: {formateur1_email}")

    # Track the created formateur for cleanup
    formateur_doc = mongo_access.users_collection.find_one({"email": formateur1_email})
    if formateur_doc:
        doc_tracker.track('users', formateur_doc['_id'])

    # === RE-VALIDATE CSV ===
    print("\n=== PHASE 3 TEST: Re-validate CSV after creating formateur ===")
    files2 = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    resp2 = authenticated_client.post("/api/users/import/process", files=files2)

    assert resp2.status_code == 200
    data2 = resp2.json()

    # After creating alice, only bob should be missing
    assert "formateurs_validation" in data2
    missing_2 = data2["formateurs_validation"]["missing_formateurs"]

    # alice should no longer be missing
    missing_emails_2 = {f["formateur_email"] for f in missing_2}
    assert formateur1_email not in missing_emails_2, f"alice should not be missing anymore, but missing list is: {missing_emails_2}"

    # bob should still be missing
    assert formateur2_email in missing_emails_2, f"bob should still be missing, but missing list is: {missing_emails_2}"

    print(f"[OK] After creating alice: {len(missing_2)} formateur(s) still missing")
    print(f"  Still missing: {missing_emails_2}")

    # === VERIFY PHASE 3 LOGIC ===
    # This proves that re-uploading the same file correctly:
    # 1. Detected that alice now exists (removed from missing list)
    # 2. Kept bob in missing list (still doesn't exist)
    # 3. Did NOT proceed to preview (because bob is still missing)

    print("\n[OK] PHASE 3 RE-VALIDATION TEST PASSED")
    print("  CSV correctly re-validates after formateur creation")
    print(f"  Stage 1: {len(missing_1)} formateurs missing")
    print(f"  Stage 2: {len(missing_2)} formateurs missing (after creating 1)")
    print("  Partial success verified - loading state would show updated table")


def test_phase3_full_revalidation_success(authenticated_client, mongo_access, doc_tracker):
    """
    Backend CSV Re-processing: Full Success

    Scenario (testing backend API behavior):
    1. Pre-create formateur in database
    2. Upload CSV containing that formateur via /api/users/import/process
    3. Verify API returns formateurs_validation=null (all formateurs valid)
    4. Verify API returns preview data (no missing formateurs, ready to import)

    This tests that when all formateurs exist, the API skips the
    missing_formateurs status and proceeds directly to preview.
    Frontend Phase 3 benefits from this: after creating missing formateurs,
    re-validation may jump straight to preview status.
    """

    csv_content = """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
ISEN-Phase3-Complete,CLARK,Charlie,charlie.phase3.complete@test.com,SMITH,Frank,frank.smith@test.com"""

    formateur_email = "charlie.phase3.complete@test.com"

    # Clean up
    mongo_access.users_collection.delete_many(
        {"email": {"$in": [formateur_email, "frank.smith@test.com"]}}
    )

    # Create formateur BEFORE upload (so no missing formateurs)
    print("\n=== PHASE 3 FULL SUCCESS TEST: Pre-create formateur ===")
    create_data = {
        "email": formateur_email,
        "nom": "Test",
        "prenom": "Formateur",
        "roles": ["Formateur"],
        "is_active": True,
        "organism_id": ORG_ID_STRING
    }
    resp_create = authenticated_client.post("/api/users/management/create", json=create_data)
    assert resp_create.status_code == 201
    print(f"[OK] Pre-created formateur: {formateur_email}")

    # Track the created formateur for cleanup
    formateur_doc = mongo_access.users_collection.find_one({"email": formateur_email})
    if formateur_doc:
        doc_tracker.track('users', formateur_doc['_id'])

    # Upload CSV - should go straight to preview (no missing formateurs)
    print("\n=== PHASE 3 FULL SUCCESS TEST: Upload CSV ===")
    files = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    resp = authenticated_client.post("/api/users/import/process", files=files)

    assert resp.status_code == 200, f"Upload failed: {resp.status_code} - {resp.text}"
    data = resp.json()

    print(f"Response data: {json.dumps(data, indent=2, default=str)}")

    # When all formateurs are valid, formateurs_validation is None
    # and we proceed directly to preview status
    if data.get("formateurs_validation") is None:
        # All formateurs validated successfully - should have preview data
        print("[OK] All formateurs validated (formateurs_validation is None)")
        assert "preview" in data, "Should have preview when all formateurs valid"
        assert len(data["preview"]) > 0, "Preview should have user data"
        print(f"[OK] CSV generated preview with {len(data['preview'])} users")
    else:
        # There are missing formateurs
        missing = data.get("formateurs_validation", {}).get("missing_formateurs", [])
        print(f"[FAIL] Still have {len(missing)} missing formateurs: {[f.get('formateur_email') for f in missing]}")
        raise AssertionError("Expected all formateurs to be valid but found missing list")
    print("\n[SUCCESS] PHASE 3 FULL SUCCESS TEST PASSED")
    print("  When all formateurs exist, CSV proceeds directly to preview")
    print("  No re-validation needed, user sees full import ready")
