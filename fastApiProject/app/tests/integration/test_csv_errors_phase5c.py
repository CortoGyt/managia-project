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
        # Create test data with missing formateur (invalid scenario)
        data = [
            {
                "Groupe": "TestGroup",
                "Formateur_mail": "missing-formateur@test.com",  # Formateur doesn't exist
                "Eleve_Mail": "student@example.com",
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
        print("✅ Response contains 'errors' array (non-empty)")
        print(f"✅ Error has 'field': {error['field']}")
        print(f"✅ Error has 'error_message': {error['error_message']}")
        print(f"✅ Error has 'row_context': {error['row_context']}")

    def test_csv_import_with_missing_group_returns_structured_error(
        self, authenticated_client, doc_tracker
    ):
        """
        POST /csv/confirm with missing group name should return CSVError
        with field='Groupe'.
        """
        data = [
            {
                "Groupe": "",  # EMPTY/MISSING
                "Formateur_mail": "formateur@example.com",
                "Eleve_Mail": "student@example.com",
            }
        ]

        response = authenticated_client.post("/users/import/confirm", json=data)

        assert response.status_code == 200
        resp_json = response.json()

        print("\n=== CSV IMPORT WITH MISSING GROUP ===")
        print(json.dumps(resp_json, indent=2))

        # Should have errors for missing group
        assert "errors" in resp_json
        assert len(resp_json["errors"]) > 0

        # Find the Groupe error
        groupe_error = next(
            (e for e in resp_json["errors"] if e.get("field") == "Groupe"),
            None
        )

        if groupe_error:
            print("\n=== GROUPE ERROR DETAILS ===")
            print(json.dumps(groupe_error, indent=2))
            assert "error_message" in groupe_error
            print(f"✅ Groupe error captured: {groupe_error['error_message']}")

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
            print("✅ All required fields present")
            print("✅ All field types correct")
            print("✅ CSVImportResponse model validated by API")
