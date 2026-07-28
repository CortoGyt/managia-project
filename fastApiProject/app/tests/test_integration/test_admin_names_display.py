"""
Integration tests for admin names display in organization admins endpoint.
Tests that prenom and nom fields are properly returned and displayed.
"""

import pytest
import uuid
from bson import ObjectId
from fastApiProject.app.core.security import hash_password
from fastApiProject.app.crud.users_crud import UserCRUD
from fastApiProject.app.models.users_model import UserCreate
from fastApiProject.app.services.organisme_service import organisme_service


class TestAdminNamesDisplay:
    """Test admin names are properly displayed in the endpoint."""

    def test_get_org_admins_returns_prenom_nom_fields(self, client, doc_tracker, headers_superadmin):
        """
        Verify that GET /organismes/{org_id}/admins returns admin objects with prenom and nom fields.
        """
        users_crud = UserCRUD()

        # Create admin user for the org with prenom/nom (now required)
        unique_email = f"admin.no.names.{uuid.uuid4().hex[:8]}@test.com"
        admin_user = UserCreate(
            email=unique_email,
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hash_password("TestTest123"),
            is_active=True,
            nom="TestNom",
            prenom="TestPrenom",
        )
        created_admin = users_crud.create_user(admin_user)
        admin_id = str(created_admin["_id"])
        doc_tracker.track("users", ObjectId(admin_id))

        # Create test org
        unique_org_name = f"Test Org for Admin Names {uuid.uuid4().hex[:8]}"
        org_data = {
            "nom": unique_org_name,
            "adresse": "123 Test St",
            "ville": "TestCity",
            "code_postal": "12345",
            "contact": "test@test.com",
            "org_code": "TESTORG"
        }
        created_org = organisme_service.create_organisme(org_data)
        org_id = str(created_org["_id"])
        doc_tracker.track("organismes", created_org["_id"])

        # Link admin to org
        organisme_service._link_existing_admin(org_id, admin_id)

        # Get org admins endpoint with auth
        response = client.get(f"/api/organismes/{org_id}/admins", headers=headers_superadmin)

        assert response.status_code == 200
        admins = response.json()

        assert len(admins) > 0
        first_admin = admins[0]

        # Check that all expected fields are present
        assert "id" in first_admin or "_id" in first_admin
        assert "email" in first_admin
        assert "prenom" in first_admin
        assert "nom" in first_admin
        assert "is_active" in first_admin
        assert "is_primary" in first_admin

        print(f"Admin response: {first_admin}")

    def test_get_org_admins_with_names(self, client, doc_tracker, headers_superadmin):
        """
        Test that when admins have prenom/nom values, they are returned correctly.
        """
        users_crud = UserCRUD()

        # Create admin user WITH prenom and nom
        unique_email = f"admin_with_name.{uuid.uuid4().hex[:8]}@test.com"
        admin_user = UserCreate(
            email=unique_email,
            password="TestTest123",  # pragma: allowlist secret
            roles=["Admin"],
            hashed_password=hash_password("TestTest123"),
            is_active=True,
            prenom="Jean",
            nom="Dupont"
        )
        created_admin = users_crud.create_user(admin_user)
        admin_id = str(created_admin["_id"])
        doc_tracker.track("users", ObjectId(admin_id))

        # Create test org
        unique_org_name = f"Test Org for Admin With Names {uuid.uuid4().hex[:8]}"
        org_data = {
            "nom": unique_org_name,
            "adresse": "456 Test Ave",
            "ville": "TestCity2",
            "code_postal": "54321",
            "contact": "test2@test.com",
            "org_code": "TESTORG"
        }
        created_org = organisme_service.create_organisme(org_data)
        org_id = str(created_org["_id"])
        doc_tracker.track("organismes", created_org["_id"])

        # Link admin to org
        organisme_service._link_existing_admin(org_id, admin_id)

        # Get org admins endpoint with auth
        response = client.get(f"/api/organismes/{org_id}/admins", headers=headers_superadmin)

        assert response.status_code == 200
        admins = response.json()

        assert len(admins) > 0
        first_admin = admins[0]

        # Check that prenom and nom are populated
        assert first_admin.get("prenom") == "Jean"
        assert first_admin.get("nom") == "Dupont"
        assert first_admin.get("email") == unique_email
        print(f"Admin with names: {first_admin}")
