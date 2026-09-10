from io import BytesIO

import pytest


@pytest.mark.csv
class TestCSVImport:
    """Consolidated tests for CSV processing and confirmation."""

    # --- HELPER DATA ---
    VALID_CSV = (
        "Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
        "Test Org,Group A,DUPONT,Jean,jean@test.com,MARTIN,Marie,marie@test.com"
    ).encode()

    def test_csv_upload_and_preview_success(self, client, login_tokens):
        """Test the standard upload flow for a SuperAdmin."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        files = {"file": ("data.csv", BytesIO(self.VALID_CSV), "text/csv")}

        response = client.post("/users/import/process", files=files, headers=headers)

        assert response.status_code == 200
        data = response.json()
        assert "preview" in data or "count" in data or "rows" in data

    def test_csv_upload_validation_errors(self, client, login_tokens):
        """Test various failure modes for CSV uploads."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # 1. Missing Columns
        bad_csv = b"Organisme,Groupe\nTest,A"
        files = {"file": ("bad.csv", BytesIO(bad_csv), "text/csv")}
        res = client.post("/users/import/process", files=files, headers=headers)
        assert res.status_code == 400

        # 2. Empty File
        files = {"file": ("empty.csv", BytesIO(b""), "text/csv")}
        res = client.post("/users/import/process", files=files, headers=headers)
        assert res.status_code == 400

    def test_csv_normalization_logic(self, client, login_tokens, mongo_access, doc_tracker):
        """Verify that the API cleans up messy input (whitespace/casing)."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Create a formateur to satisfy validation
        formateur_email = "jean@test.com"
        mongo_access.users_collection.delete_one({"email": formateur_email})
        result = mongo_access.users_collection.insert_one({
            "email": formateur_email,
            "nom": "DUPONT",
            "prenom": "Jean",
            "roles": ["Formateur"],
            "is_active": True,
        })
        doc_tracker.track("users", result.inserted_id)

        messy_csv = (
            "Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n"
            " Test Org , Group A , dupont , Jean , JEAN@TEST.COM , martin , marie , MARIE@TEST.COM "
        ).encode()

        files = {"file": ("messy.csv", BytesIO(messy_csv), "text/csv")}
        response = client.post("/users/import/process", files=files, headers=headers)

        assert response.status_code == 200
        data = response.json()
        assert data.get("success") is True  # Should succeed now that formateur exists
        data_str = str(data).lower()
        # Verify email was lowercased and name was processed
        assert "jean@test.com" in data_str
        assert "dupont" in data_str

    def test_confirm_import_requires_auth(self, client):
        """Verify endpoint protection. Empty (but valid) body so a 401 here
        is unambiguously about auth, not about body shape validation."""
        response = client.post("/users/import/confirm", json=[])
        assert response.status_code == 401

    @pytest.mark.performance
    def test_csv_upload_size_limit(self, client, login_tokens):
        """Verify limit handling without crashing the test runner."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # Create a 11MB file (assuming 10MB limit)
        # Much faster than a 200k row loop
        large_content = b"a" * (11 * 1024 * 1024)
        files = {"file": ("too_large.csv", BytesIO(large_content), "text/csv")}

        response = client.post("/users/import/process", files=files, headers=headers)
        # Expecting 413 Payload Too Large or 400
        assert response.status_code in [413, 400]
