"""
CSV Formateur Validation Tests
==============================

Tests to verify that CSV import validates all formateurs exist in the database
at the preview stage, rejecting imports with missing formateurs before any
data reaches the confirm stage. This prevents silent skipping of students.

Pattern: mirrors migration script dry-run validation before applying changes.
"""

import json
import pytest
from datetime import datetime
from bson import ObjectId
from app.tests.conftest import track_users_by_email


class TestFormateursValidationInPreview:
    """
    Verify that /process endpoint validates formateurs exist and returns
    detailed validation report if any are missing.
    """

    def test_process_with_all_formateurs_existing_returns_preview(
        self, authenticated_client, mongo_access, doc_tracker
    ):
        """
        POST /csv/process with all formateurs existing should return
        success=true with preview data.
        """
        # Create test organisation
        org = {
            "nom": "Test Org",
            "adresse": "1 Rue Test",
            "ville": "Testville",
            "code_postal": "00000",
            "contact": "contact@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.utcnow()
        }
        org_res = mongo_access.organismes_collection.insert_one(org)
        org_id = org_res.inserted_id
        doc_tracker.track('organismes', org_id)

        # Create formateurs in database
        formateur1_email = "jean.dupont@example.com"
        formateur2_email = "marie.martin@example.com"

        formateur1 = {
            "email": formateur1_email,
            "nom": "DUPONT",
            "prenom": "Jean",
            "roles": ["Formateur"],
            "is_active": True,
            "organism_id": org_id,
            "matricule": "TEST-XX-001",
            "created_at": datetime.utcnow(),
        }
        formateur2 = {
            "email": formateur2_email,
            "nom": "MARTIN",
            "prenom": "Marie",
            "roles": ["Formateur"],
            "is_active": True,
            "organism_id": org_id,
            "matricule": "TEST-XX-002",
            "created_at": datetime.utcnow(),
        }

        res1 = mongo_access.users_collection.insert_one(formateur1)
        res2 = mongo_access.users_collection.insert_one(formateur2)
        doc_tracker.track('users', res1.inserted_id)
        doc_tracker.track('users', res2.inserted_id)

        # Create CSV with existing formateurs
        csv_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"Group1,DUPONT,Jean,{formateur1_email},ELEVE1,Alice,alice@example.com\n"
            f"Group2,MARTIN,Marie,{formateur2_email},ELEVE2,Bob,bob@example.com\n"
        )

        # POST to /process endpoint
        files = {"file": ("test_valid.csv", csv_content, "text/csv")}
        response = authenticated_client.post("/users/import/process", files=files)

        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"

        resp_json = response.json()
        print("\n=== PREVIEW WITH VALID FORMATEURS ===")
        print(json.dumps(resp_json, indent=2, default=str))

        # Verify response structure
        assert resp_json.get("success") is True, "Preview should succeed with valid formateurs"
        assert isinstance(resp_json.get("preview"), list), "Should have preview data"
        assert len(resp_json.get("preview", [])) > 0, "Preview should have rows"
        assert resp_json.get("formateurs_validation") is None, "Should not have validation report when all formateurs exist"

    def test_process_with_missing_formateurs_returns_validation_report(
        self, authenticated_client, mongo_access, doc_tracker
    ):
        """
        POST /csv/process with missing formateurs should return
        success=false with detailed validation report showing:
        - Which formateurs are missing
        - Which groups are affected
        - How many students are affected
        """
        # Create test organisation
        org = {
            "nom": "Test Org",
            "adresse": "1 Rue Test",
            "ville": "Testville",
            "code_postal": "00000",
            "contact": "contact@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.utcnow()
        }
        org_res = mongo_access.organismes_collection.insert_one(org)
        org_id = org_res.inserted_id
        doc_tracker.track('organismes', org_id)

        # Create ONLY ONE formateur
        existing_formateur_email = "existing@example.com"
        formateur_doc = {
            "email": existing_formateur_email,
            "nom": "EXISTING",
            "prenom": "Existing",
            "roles": ["Formateur"],
            "is_active": True,
            "organism_id": org_id,
            "matricule": "TEST-XX-001",
            "created_at": datetime.utcnow(),
        }
        res = mongo_access.users_collection.insert_one(formateur_doc)
        doc_tracker.track('users', res.inserted_id)

        # Create CSV with MIX of existing and missing formateurs
        missing_formateur1 = "missing.formateur1@example.com"
        missing_formateur2 = "missing.formateur2@example.com"

        csv_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"GroupA,DUPONT,Jean,{missing_formateur1},ELEVE1,Alice,alice1@example.com\n"
            f"GroupA,DUPONT,Jean,{missing_formateur1},ELEVE2,Bob,bob1@example.com\n"
            f"GroupB,MARTIN,Marie,{missing_formateur2},ELEVE3,Charlie,charlie1@example.com\n"
            f"GroupC,EXISTING,Existing,{existing_formateur_email},ELEVE4,Diana,diana1@example.com\n"
        )

        # POST to /process endpoint
        files = {"file": ("test_missing.csv", csv_content, "text/csv")}
        response = authenticated_client.post("/users/import/process", files=files)

        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"

        resp_json = response.json()
        print("\n=== PREVIEW WITH MISSING FORMATEURS ===")
        print(json.dumps(resp_json, indent=2, default=str))

        # Verify response structure
        assert resp_json.get("success") is False, "Preview should fail when formateurs missing"
        assert resp_json.get("preview") == [], "Preview should be empty when validation fails"

        # Verify validation report
        validation = resp_json.get("formateurs_validation")
        assert validation is not None, "Should have formateurs_validation report"
        assert validation.get("total_missing_formateurs") == 2, "Should report 2 missing formateurs"
        assert validation.get("total_affected_groups") == 2, "Should report 2 affected groups (GroupA and GroupB)"
        assert validation.get("total_affected_eleves") == 3, "Should report 3 affected students (2 in GroupA, 1 in GroupB)"

        # Verify missing formateurs list
        missing_list = validation.get("missing_formateurs", [])
        assert len(missing_list) == 2, "Should have 2 missing formateur entries"

        # Find missing_formateur1 entry
        missing1_entry = next((f for f in missing_list if f["formateur_email"] == missing_formateur1), None)
        assert missing1_entry is not None, f"Should have entry for {missing_formateur1}"
        assert missing1_entry["total_eleves"] == 2, "missing_formateur1 should affect 2 students"
        assert len(missing1_entry["affected_groups"]) == 1, "missing_formateur1 should affect 1 group"
        assert missing1_entry["affected_groups"][0]["groupe_name"] == "GroupA"
        assert missing1_entry["affected_groups"][0]["eleve_count"] == 2

        # Find missing_formateur2 entry
        missing2_entry = next((f for f in missing_list if f["formateur_email"] == missing_formateur2), None)
        assert missing2_entry is not None, f"Should have entry for {missing_formateur2}"
        assert missing2_entry["total_eleves"] == 1, "missing_formateur2 should affect 1 student"
        assert len(missing2_entry["affected_groups"]) == 1, "missing_formateur2 should affect 1 group"
        assert missing2_entry["affected_groups"][0]["groupe_name"] == "GroupB"
        assert missing2_entry["affected_groups"][0]["eleve_count"] == 1

    def test_process_missing_formateurs_prevents_silent_eleve_drops(
        self, authenticated_client, mongo_access, doc_tracker
    ):
        """
        Verify that with missing formateurs validation, students are NOT silently dropped.
        User gets detailed report of impact, must fix before import proceeds.

        Acceptance: No CSV with missing formateurs reaches /confirm endpoint.
        """
        # Create test organisation
        org = {
            "nom": "Test Org",
            "adresse": "1 Rue Test",
            "ville": "Testville",
            "code_postal": "00000",
            "contact": "contact@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.utcnow()
        }
        org_res = mongo_access.organismes_collection.insert_one(org)
        org_id = org_res.inserted_id
        doc_tracker.track('organismes', org_id)

        # CSV with completely missing formateurs
        missing_formateur = "completely.missing@example.com"
        csv_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"GroupX,UNKNOWN,Unknown,{missing_formateur},STUDENT1,First,first@example.com\n"
            f"GroupX,UNKNOWN,Unknown,{missing_formateur},STUDENT2,Second,second@example.com\n"
            f"GroupX,UNKNOWN,Unknown,{missing_formateur},STUDENT3,Third,third@example.com\n"
        )

        # Process CSV - should reject at preview stage
        files = {"file": ("test_reject.csv", csv_content, "text/csv")}
        response = authenticated_client.post("/users/import/process", files=files)

        assert response.status_code == 200
        resp_json = response.json()

        # CRITICAL: Import should be rejected
        assert resp_json.get("success") is False, "Import should be rejected due to missing formateurs"

        # CRITICAL: Preview should be empty (nothing reaches confirm)
        assert resp_json.get("preview") == [], "Preview should be empty, preventing silent drops"

        # CRITICAL: User gets clear report
        validation = resp_json.get("formateurs_validation")
        assert validation is not None
        assert validation["total_affected_eleves"] == 3, "User should see that 3 students would be affected"

        # Try to bypass validation by going directly to /confirm with the parsed CSV data
        # This should still work as designed (confirm validates too), but the user already
        # got rejected at /process, so this scenario shouldn't happen in normal workflow.

    def test_process_formateur_validation_multiple_groups_per_formateur(
        self, authenticated_client, mongo_access, doc_tracker
    ):
        """
        Verify validation report correctly aggregates groups and student counts
        when one formateur teaches multiple groups.
        """
        # Create test organisation
        org = {
            "nom": "Test Org",
            "adresse": "1 Rue Test",
            "ville": "Testville",
            "code_postal": "00000",
            "contact": "contact@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.utcnow()
        }
        org_res = mongo_access.organismes_collection.insert_one(org)
        org_id = org_res.inserted_id
        doc_tracker.track('organismes', org_id)

        # CSV: one missing formateur teaching 3 groups
        missing_formateur = "multi.group@example.com"
        csv_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"Group1,PROF,John,{missing_formateur},S1,First,s1@example.com\n"
            f"Group1,PROF,John,{missing_formateur},S2,Second,s2@example.com\n"
            f"Group2,PROF,John,{missing_formateur},S3,Third,s3@example.com\n"
            f"Group3,PROF,John,{missing_formateur},S4,Fourth,s4@example.com\n"
        )

        files = {"file": ("test_multi.csv", csv_content, "text/csv")}
        response = authenticated_client.post("/users/import/process", files=files)

        assert response.status_code == 200
        resp_json = response.json()

        assert resp_json.get("success") is False

        validation = resp_json.get("formateurs_validation")
        assert validation["total_missing_formateurs"] == 1
        assert validation["total_affected_groups"] == 3, "Should report 3 groups affected"
        assert validation["total_affected_eleves"] == 4, "Should report 4 students affected"

        # Verify breakdown per group
        missing_entry = validation["missing_formateurs"][0]
        groups = missing_entry["affected_groups"]
        assert len(groups) == 3
        assert groups[0]["groupe_name"] == "Group1" and groups[0]["eleve_count"] == 2
        assert groups[1]["groupe_name"] == "Group2" and groups[1]["eleve_count"] == 1
        assert groups[2]["groupe_name"] == "Group3" and groups[2]["eleve_count"] == 1


class TestFormateursValidationReValidationFlow:
    """
    Verify that user can add missing formateurs and re-validate the same CSV
    in the same workflow without re-uploading the file.
    """

    def test_add_formateur_then_revalidate_csv_succeeds(
        self, authenticated_client, mongo_access, doc_tracker
    ):
        """
        Integration flow:
        1. Upload CSV with missing formateur → validation fails
        2. User adds formateur via user management API
        3. User re-validates same CSV (re-upload)
        4. Validation passes → preview returned
        5. User confirms import → succeeds
        """
        # Create test organisation
        org = {
            "nom": "Test Org",
            "adresse": "1 Rue Test",
            "ville": "Testville",
            "code_postal": "00000",
            "contact": "contact@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.utcnow()
        }
        org_res = mongo_access.organismes_collection.insert_one(org)
        org_id = org_res.inserted_id
        doc_tracker.track('organismes', org_id)

        missing_formateur_email = "eventually.added@example.com"
        eleve_email = "student@example.com"

        # Ensure formateur and eleve don't exist from previous test runs
        mongo_access.users_collection.delete_many({"email": {"$in": [missing_formateur_email, eleve_email]}})

        # Ensure group doesn't exist from previous test runs (any org, to catch stale data)
        mongo_access.group_collection.delete_many({"name": "TestGroup"})

        # CSV with missing formateur
        csv_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"TestGroup,NEWPROF,John,{missing_formateur_email},STUDENT,Alice,{eleve_email}\n"
        )

        # STEP 1: Upload CSV, validation fails
        print("\n=== STEP 1: Upload CSV with missing formateur ===")
        files = {"file": ("test_revalidate.csv", csv_content, "text/csv")}
        response1 = authenticated_client.post("/users/import/process", files=files)
        assert response1.status_code == 200
        resp1_json = response1.json()

        print(json.dumps(resp1_json, indent=2, default=str))

        assert resp1_json.get("success") is False, "First validation should fail (formateur missing)"
        assert resp1_json.get("preview") == [], "Preview should be empty on failed validation"
        validation1 = resp1_json.get("formateurs_validation")
        assert validation1 is not None
        assert validation1["total_missing_formateurs"] == 1
        assert validation1["total_affected_eleves"] == 1

        # STEP 2: User adds missing formateur via user management
        print("\n=== STEP 2: Create missing formateur in database ===")
        formateur_doc = {
            "email": missing_formateur_email,
            "nom": "NEWPROF",
            "prenom": "John",
            "roles": ["Formateur"],
            "is_active": True,
            "organism_id": org_id,
            "matricule": "TEST-XX-001",
            "created_at": datetime.utcnow(),
        }
        res_formateur = mongo_access.users_collection.insert_one(formateur_doc)
        doc_tracker.track('users', res_formateur.inserted_id)

        # Verify formateur was created
        formateur_check = mongo_access.users_collection.find_one({"email": missing_formateur_email})
        assert formateur_check is not None, "Formateur should be in database"
        print(f" Formateur created: {missing_formateur_email}")

        # STEP 3: User re-uploads/re-validates same CSV
        print("\n=== STEP 3: Re-validate CSV (formateur now exists) ===")
        files = {"file": ("test_revalidate.csv", csv_content, "text/csv")}
        response2 = authenticated_client.post("/users/import/process", files=files)
        assert response2.status_code == 200
        resp2_json = response2.json()

        print(json.dumps(resp2_json, indent=2, default=str))

        # CRITICAL: This time validation should pass
        assert resp2_json.get("success") is True, "Second validation should pass (formateur now exists)"
        assert isinstance(resp2_json.get("preview"), list), "Should have preview data"
        assert len(resp2_json.get("preview", [])) > 0, "Preview should have rows"
        assert resp2_json.get("formateurs_validation") is None, "Should not have validation error report"
        print(" Validation passed after formateur was added")

        # STEP 4: User confirms import
        print("\n=== STEP 4: Confirm import ===")
        preview = resp2_json.get("preview")
        response3 = authenticated_client.post("/users/import/confirm", json=preview)
        assert response3.status_code == 200
        resp3_json = response3.json()

        print(json.dumps(resp3_json, indent=2, default=str))

        # Import should succeed
        assert resp3_json.get("success") is True, "Import should succeed"
        # At least one user created (the eleve)
        assert resp3_json.get("users", 0) >= 1, "Should have created at least one user (eleve)"

        # Track group created during import (scoped by name + organism_id)
        group_docs = list(mongo_access.group_collection.find({"name": "TestGroup", "organism_id": str(org_id)}))
        assert len(group_docs) == 1, f"Expected 1 group, found {len(group_docs)}: {[g['_id'] for g in group_docs]}"
        doc_tracker.track("group", group_docs[0]["_id"])

        # Track eleve created via API for cleanup
        track_users_by_email(mongo_access, doc_tracker, [eleve_email])

        # Verify eleve was created in DB
        eleve_check = mongo_access.users_collection.find_one({"email": eleve_email})
        assert eleve_check is not None, "Eleve should be created in database"
        doc_tracker.track('users', eleve_check.get('_id'))
        print(f" Eleve created: {eleve_email}")

    def test_single_formateur_missing_then_added_then_revalidate(
        self, authenticated_client, mongo_access, doc_tracker
    ):
        """
        Test re-validation flow with ONE group (1 CSV = 1 group constraint).

        1. Create CSV with missing formateur -> validation fails with report
        2. Add formateur to DB
        3. Re-validate CSV -> validation passes
        4. Confirm import -> students created
        """
        # Create test organisation
        org = {
            "nom": "Test Org",
            "adresse": "1 Rue Test",
            "ville": "Testville",
            "code_postal": "00000",
            "contact": "contact@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.utcnow()
        }
        org_res = mongo_access.organismes_collection.insert_one(org)
        org_id = org_res.inserted_id
        doc_tracker.track('organismes', org_id)

        missing_prof = "eventually.added.prof2@example.com"
        student1_email = "revalidate.student1@example.com"
        student2_email = "revalidate.student2@example.com"
        student3_email = "revalidate.student3@example.com"

        # Ensure they don't exist from previous runs
        mongo_access.users_collection.delete_many({"email": {"$in": [missing_prof, student1_email, student2_email, student3_email]}})

        # CSV with ONE group and ONE missing formateur (1 CSV = 1 group constraint)
        csv_content = (
            "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            f"SingleGroup,PROF,John,{missing_prof},S1,Alice,{student1_email}\n"
            f"SingleGroup,PROF,John,{missing_prof},S2,Bob,{student2_email}\n"
            f"SingleGroup,PROF,John,{missing_prof},S3,Charlie,{student3_email}\n"
        )

        # STEP 1: Initial validation - formateur missing
        print("\n=== STEP 1: Initial validation (formateur missing) ===")
        files = {"file": ("test_single_group.csv", csv_content, "text/csv")}
        response1 = authenticated_client.post("/users/import/process", files=files)
        assert response1.status_code == 200
        resp1_json = response1.json()

        assert resp1_json.get("success") is False
        validation1 = resp1_json.get("formateurs_validation")
        assert validation1["total_missing_formateurs"] == 1
        assert validation1["total_affected_eleves"] == 3
        print(" Initial validation: 1 missing formateur, 3 affected students")

        # STEP 2: Add missing formateur
        print("\n=== STEP 2: Add formateur ===")
        formateur_doc = {
            "email": missing_prof,
            "nom": "PROF",
            "prenom": "John",
            "roles": ["Formateur"],
            "is_active": True,
            "organism_id": org_id,
            "matricule": "TEST-XX-001",
            "created_at": datetime.utcnow(),
        }
        res1 = mongo_access.users_collection.insert_one(formateur_doc)
        doc_tracker.track('users', res1.inserted_id)
        print(f" Created {missing_prof}")

        # STEP 3: Re-validate - should pass now
        print("\n=== STEP 3: Re-validate (formateur added) ===")
        files = {"file": ("test_single_group.csv", csv_content, "text/csv")}
        response2 = authenticated_client.post("/users/import/process", files=files)
        assert response2.status_code == 200
        resp2_json = response2.json()

        # Should pass now
        assert resp2_json.get("success") is True, "Should pass (formateur exists)"
        assert resp2_json.get("formateurs_validation") is None
        preview = resp2_json.get("preview")
        assert len(preview) > 0, "Should have preview"
        print(" Re-validation passed: formateur exists")

        # STEP 4: Confirm import
        print("\n=== STEP 4: Confirm import ===")
        response3 = authenticated_client.post("/users/import/confirm", json=preview)
        assert response3.status_code == 200
        resp3_json = response3.json()

        assert resp3_json.get("success") is True
        assert resp3_json.get("users", 0) >= 3, "Should have created 3 students"
        print(" Import succeeded: 3 students created")

        # Track group created during import (scoped by name + organism_id)
        group_docs = list(mongo_access.group_db.find({"name": "SingleGroup", "organism_id": str(org_id)}))
        assert len(group_docs) == 1, f"Expected 1 group, found {len(group_docs)}: {[g['_id'] for g in group_docs]}"
        doc_tracker.track("group", group_docs[0]["_id"])

        # Track the created students for cleanup
        track_users_by_email(mongo_access, doc_tracker, [student1_email, student2_email, student3_email])
