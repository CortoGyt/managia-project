"""
Phase 5C: CSV Per-Row Error Reporting Verification
====================================================

Tests to verify that CSV import returns structured CSVError objects
with field identification and row context, as required by Phase 5C acceptance criteria.
"""

import pytest
import json


class TestCSVErrorStructure:
    """
    Verify that CSV import with invalid rows returns CSVError objects
    with field, error_message, and row_context populated correctly.
    """

    def test_csv_import_with_invalid_email_returns_structured_errors(
        self, authenticated_client, doc_tracker
    ):
        """
        POST /csv/confirm with invalid email should return CSVImportResponse
        containing CSVError objects with field and row_context.

        Acceptance Criterion:
        - Response must contain errors array (non-empty)
        - Each error must have 'field' (column identifier)
        - Each error must have 'error_message' (description)
        - Each error should have 'row_context' (group/email context)
        """
        # Create test data with missing formateur (invalid scenario).
        # Full CSVRowData shape required now — the scenario under test is
        # "formateur not found in DB" (a legitimate soft per-row error),
        # not a malformed payload, so every field must be present.
        data = [
            {
                "Groupe": "TestGroup",
                "Formateur_NOM": "Unknown",
                "Formateur_Prénom": "Person",
                "Formateur_mail": "missing-formateur@test.com",  # Formateur doesn't exist
                "Eleve_NOM": "Student",
                "Eleve_Prenom": "Test",
                "Eleve_Mail": "student@example.com",
                "formateur_email_error": False,
                "email_error": False,
                "type": "formateur",
            }
        ]

        response = authenticated_client.post("/users/import/confirm", json=data)

        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"

        # Parse response
        resp_json = response.json()
        print("\n=== RAW API RESPONSE ===")
        print(json.dumps(resp_json, indent=2))

        # Verify structure
        assert "errors" in resp_json, "Response must contain 'errors' key"
        assert isinstance(resp_json["errors"], list), "'errors' must be a list"
        assert len(resp_json["errors"]) > 0, "'errors' must be non-empty (missing formateur should trigger error)"

        # Verify first error structure
        error = resp_json["errors"][0]
        print("\n=== FIRST ERROR OBJECT ===")
        print(json.dumps(error, indent=2))

        assert "field" in error, "CSVError must have 'field' key"
        # Field identifies the problem column
        assert error["field"] in ["Formateur", "Formateur_mail"], f"Expected field to identify formateur issue, got {error['field']}"

        assert "error_message" in error, "CSVError must have 'error_message' key"
        assert len(error["error_message"]) > 0, "error_message must not be empty"

        # row_context must be present and should include group context
        assert "row_context" in error, "CSVError must have 'row_context' key"
        assert error["row_context"] is not None, "row_context should not be null"
        assert "Groupe" in error["row_context"], "row_context should include group information"

        print("\n=== ACCEPTANCE CRITERIA MET ===")
        print("[OK] Response contains 'errors' array (non-empty)")
        print(f"[OK] Error has 'field': {error['field']}")
        print(f"[OK] Error has 'error_message': {error['error_message']}")
        print(f"[OK] Error has 'row_context': {error['row_context']}")

    def test_csv_import_with_missing_group_returns_422(
        self, authenticated_client, doc_tracker
    ):
        """
        POST /csv/confirm with an empty Groupe is now rejected at the API
        boundary (422) by CSVRowData's min_length=1 constraint, instead of
        reaching csv_service.py as a soft per-row CSVError.

        This is a deliberate behavior change: a real CSV processed through
        /process can never produce a row with an empty Groupe (_group_rows
        filters those out before they exist), so a request shaped like this
        can only come from a malformed or hand-crafted payload bypassing
        /process entirely — exactly the case that should fail the whole
        batch outright, not be tolerated as a soft, per-row error.
        """
        data = [
            {
                "Groupe": "",  # EMPTY — now a 422, not a per-row CSVError
                "Formateur_NOM": "Test",
                "Formateur_Prénom": "Formateur",
                "Formateur_mail": "formateur@example.com",
                "Eleve_NOM": "Test",
                "Eleve_Prenom": "Student",
                "Eleve_Mail": "student@example.com",
                "formateur_email_error": False,
                "email_error": False,
                "type": "formateur",
            }
        ]

        response = authenticated_client.post("/users/import/confirm", json=data)

        assert response.status_code == 422, (
            f"Expected 422 (Pydantic rejects empty Groupe at the API boundary), "
            f"got {response.status_code}: {response.text}"
        )

        resp_json = response.json()
        print("\n=== CSV IMPORT WITH MISSING GROUP (422) ===")
        print(json.dumps(resp_json, indent=2))

        # Verify new standardized error format from ERROR_HANDLING.md
        assert resp_json["error"] == "validation_error", (
            f"Expected error type 'validation_error', got {resp_json.get('error')}"
        )
        assert "message" in resp_json, "Response must contain 'message' field"
        assert resp_json["status"] == 422, (
            f"Expected status 422, got {resp_json.get('status')}"
        )
        assert "request_id" in resp_json, "Response must contain 'request_id' for tracing"

        # Verify 'errors' array structure
        assert "errors" in resp_json, "Response must contain 'errors' array"
        assert isinstance(resp_json["errors"], list), "'errors' must be a list"
        assert len(resp_json["errors"]) > 0, "'errors' must be non-empty"

        # Verify each error contains required fields
        error = resp_json["errors"][0]
        assert "field" in error, "Each error must have 'field' key"
        assert "message" in error, "Each error must have 'message' key"
        assert "type" in error, "Each error must have 'type' key"

        # Verify that 'field' references the Groupe column that failed validation
        assert "Groupe" in error["field"], (
            f"Expected 'Groupe' in field path, got {error['field']}"
        )

    def test_csv_import_response_model_structure(
        self, authenticated_client, doc_tracker
    ):
        """
        Verify that CSVImportResponse has all expected fields:
        - success (boolean)
        - users (int)
        - groups (int)
        - emails_sent (int)
        - errors (List[CSVError])
        """
        # Empty data to get minimal response
        data = []

        response = authenticated_client.post("/users/import/confirm", json=data)

        # Empty data might return 400, that's ok - we just want to check structure when it does return
        if response.status_code == 200:
            resp_json = response.json()

            print("\n=== CSVImportResponse STRUCTURE ===")
            print(json.dumps(resp_json, indent=2))

            # Verify all required fields
            assert "success" in resp_json, "Must have 'success'"
            assert "users" in resp_json, "Must have 'users'"
            assert "groups" in resp_json, "Must have 'groups'"
            assert "emails_sent" in resp_json, "Must have 'emails_sent'"
            assert "errors" in resp_json, "Must have 'errors'"

            # Verify types
            assert isinstance(resp_json["success"], bool)
            assert isinstance(resp_json["users"], int)
            assert isinstance(resp_json["groups"], int)
            assert isinstance(resp_json["emails_sent"], int)
            assert isinstance(resp_json["errors"], list)

            print("\n=== STRUCTURE VERIFICATION ===")
            print("[SUCCESS] All required fields present")
            print("[SUCCESS] All field types correct")
            print("[SUCCESS] CSVImportResponse model validated by API")
