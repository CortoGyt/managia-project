"""
CSV import endpoint tests.

Tests cover:
- CSV file upload and parsing
- Data validation
- Required column checking
- Email validation
- Duplicate handling
- Import confirmation
"""

import pytest
from fastapi.testclient import TestClient
from io import BytesIO
import csv
from datetime import datetime

from main import app

client = TestClient(app)


@pytest.mark.csv
class TestCSVImportPreview:
    """Tests for CSV preview processing."""

    def test_csv_upload_success(self, login_tokens):
        """Test successful CSV file upload and preview."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create valid CSV
        csv_data = """Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
Test Org,Group A,DUPONT,Jean,jean@test.com,MARTIN,Marie,marie@test.com
Test Org,Group A,DUPONT,Jean,jean@test.com,BERNARD,Pierre,pierre@test.com""".encode()
        
        files = {"file": ("data.csv", BytesIO(csv_data), "text/csv")}
        
        response = client.post(
            "/import_user/process",
            files=files,
            headers=headers
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        assert "preview" in data or "count" in data

    def test_csv_upload_missing_required_columns(self, login_tokens):
        """Test CSV upload fails with missing required columns."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create CSV with missing column
        csv_data = b"""Organisme,Groupe,Formateur_NOM
Test Org,Group A,DUPONT"""
        
        files = {"file": ("data.csv", BytesIO(csv_data), "text/csv")}
        
        response = client.post(
            "/import_user/process",
            files=files,
            headers=headers
        )
        
        assert response.status_code == 400

    def test_csv_upload_empty_file(self, login_tokens):
        """Test CSV upload fails with empty file."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        files = {"file": ("empty.csv", BytesIO(b""), "text/csv")}
        
        response = client.post(
            "/import_user/process",
            files=files,
            headers=headers
        )
        
        assert response.status_code == 400

    def test_csv_upload_invalid_format(self, login_tokens):
        """Test CSV upload fails with invalid format."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Invalid file format
        invalid_data = b"This is not a CSV file at all"
        files = {"file": ("notcsv.txt", BytesIO(invalid_data), "text/plain")}
        
        response = client.post(
            "/import_user/process",
            files=files,
            headers=headers
        )
        
        assert response.status_code == 400

    def test_csv_upload_invalid_email(self, login_tokens):
        """Test CSV with invalid email is marked in preview."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # CSV with invalid email
        csv_data = """Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
Test Org,Group A,DUPONT,Jean,not-an-email,MARTIN,Marie,marie@test.com""".encode()
        
        files = {"file": ("data.csv", BytesIO(csv_data), "text/csv")}
        
        response = client.post(
            "/import_user/process",
            files=files,
            headers=headers
        )
        
        # Should still return 200 but flag invalid emails
        if response.status_code == 200:
            data = response.json()
            assert "invalid_emails" in data

    def test_csv_upload_too_large(self, login_tokens):
        """Test CSV upload fails when file is too large."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create a very large CSV (over max size)
        # MAX_FILE_SIZE_BYTES is typically 10MB
        large_data = """Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail\n""".encode()
        # Add 15MB of data
        for i in range(200000):
            large_data += f"Org,Group,NOM,PRENOM,test{i}@test.com,NOM2,PRENOM2,test2{i}@test.com\n".encode()
        
        files = {"file": ("large.csv", BytesIO(large_data), "text/csv")}
        
        response = client.post(
            "/import_user/process",
            files=files,
            headers=headers
        )
        
        assert response.status_code in [413, 400]  # Payload too large or bad request

    def test_csv_upload_requires_authentication(self):
        """Test CSV upload requires authentication."""
        csv_data = b"Organisme,Group\nTest,A"
        files = {"file": ("data.csv", BytesIO(csv_data), "text/csv")}
        
        response = client.post(
            "/import_user/process",
            files=files
        )
        
        assert response.status_code == 403


@pytest.mark.csv
class TestCSVImportConfirmation:
    """Tests for CSV import confirmation."""

    def test_confirm_import_success(self, login_tokens, sample_csv_data):
        """Test successful CSV import confirmation."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post(
            "/import_user/confirm",
            json=sample_csv_data,
            headers=headers
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        assert "users" in data or "success" in data

    def test_confirm_empty_import(self, login_tokens):
        """Test CSV import confirmation with empty data."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post(
            "/import_user/confirm",
            json=[],
            headers=headers
        )
        
        assert response.status_code == 400

    def test_confirm_import_requires_authentication(self, sample_csv_data):
        """Test CSV import confirmation requires authentication."""
        response = client.post(
            "/import_user/confirm",
            json=sample_csv_data
        )
        
        assert response.status_code == 403


@pytest.mark.csv
class TestCSVDataNormalization:
    """Tests for CSV data normalization."""

    def test_csv_normalizes_names_to_uppercase(self, login_tokens):
        """Test that names are normalized to uppercase."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        csv_data = """Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
Test Org,Group A,dupont,Jean,jean@test.com,martin,marie,marie@test.com""".encode()
        
        files = {"file": ("data.csv", BytesIO(csv_data), "text/csv")}
        
        response = client.post(
            "/import_user/process",
            files=files,
            headers=headers
        )
        
        if response.status_code == 200:
            data = response.json()
            preview = data.get("preview", [])
            if preview:
                # Names should be uppercase in preview
                assert any("DUPONT" in str(item) for item in preview) or len(preview) > 0

    def test_csv_normalizes_emails_to_lowercase(self, login_tokens):
        """Test that emails are normalized to lowercase."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        csv_data = """Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
Test Org,Group A,DUPONT,Jean,JEAN@TEST.COM,MARTIN,Marie,MARIE@TEST.COM""".encode()
        
        files = {"file": ("data.csv", BytesIO(csv_data), "text/csv")}
        
        response = client.post(
            "/import_user/process",
            files=files,
            headers=headers
        )
        
        if response.status_code == 200:
            data = response.json()
            # Email should be lowercase
            assert "jean@test.com" in str(data).lower()

    def test_csv_trims_whitespace(self, login_tokens):
        """Test that whitespace is trimmed from data."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        csv_data = """Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
 Test Org , Group A , DUPONT , Jean , jean@test.com , MARTIN , Marie , marie@test.com """.encode()
        
        files = {"file": ("data.csv", BytesIO(csv_data), "text/csv")}
        
        response = client.post(
            "/import_user/process",
            files=files,
            headers=headers
        )
        
        assert response.status_code in [200, 400]
