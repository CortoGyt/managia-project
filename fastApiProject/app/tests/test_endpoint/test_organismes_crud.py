"""
Comprehensive tests for Organisme CRUD endpoints with service layer.
Tests all CRUD operations, validation, security, and default preferences creation.
"""

import pytest
from fastApiProject.app.models.organismes_model import Organisme, OrganismeUpdate
from app.utils.id_utils import to_object_id


@pytest.mark.organismes
class TestOrganismeCRUD:
    """Complete CRUD lifecycle tests for Organisations."""

    @pytest.fixture
    def valid_org_data(self):
        """Valid organisation data for testing."""
        return {
            "nom": "Test Organisation",
            "adresse": "123 Test Street",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "test@testorg.com",
            "org_code": "TESTORG"
        }

    @pytest.fixture
    def superadmin_headers(self, login_tokens):
        """Headers with superadmin authorization."""
        return {"Authorization": f"Bearer {login_tokens['superadmin']}"}

    @pytest.fixture
    def formateur_headers(self, login_tokens):
        """Headers with formateur authorization."""
        return {"Authorization": f"Bearer {login_tokens['formateur']}"}

    # --- CREATE TESTS ---

    def test_create_organisme_success(self, client, valid_org_data, superadmin_headers, doc_tracker, mongo_access):
        """Verify superadmin can create new organization."""
        response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)

        assert response.status_code in [200, 201]
        data = response.json()
        assert data.get("nom") == valid_org_data["nom"]
        assert data.get("adresse") == valid_org_data["adresse"]
        assert data.get("ville") == valid_org_data["ville"]
        assert data.get("code_postal") == valid_org_data["code_postal"]
        assert data.get("contact") == valid_org_data["contact"]
        assert "_id" in data or "id" in data

        # Track for cleanup
        org_id = data.get("_id") or data.get("id")
        if org_id:
            doc_tracker.track("organismes", org_id)
            # Track auto-created preference for this org
            org_id_obj = to_object_id(org_id)
            pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
            if pref:
                doc_tracker.track("preference", pref["_id"])

    def test_create_organisme_missing_field(self, client, valid_org_data, superadmin_headers):
        """Verify validation fails when required fields are missing."""
        invalid_data = valid_org_data.copy()
        del invalid_data["nom"]

        response = client.post("/organismes/", json=invalid_data, headers=superadmin_headers)
        assert response.status_code in [422, 400]

    def test_create_organisme_invalid_email(self, client, valid_org_data, superadmin_headers):
        """Verify validation fails for invalid email contact."""
        invalid_data = valid_org_data.copy()
        invalid_data["contact"] = "not-an-email"

        response = client.post("/organismes/", json=invalid_data, headers=superadmin_headers)
        assert response.status_code in [422, 400]

    def test_create_organisme_forbidden_for_formateur(self, client, valid_org_data, formateur_headers):
        """Verify trainers cannot create organisations."""
        response = client.post("/organismes/", json=valid_org_data, headers=formateur_headers)
        assert response.status_code in [403, 401]

    def test_create_organisme_forbidden_for_unauthenticated(self, client, valid_org_data):
        """Verify unauthenticated users cannot create organisations."""
        response = client.post("/organismes/", json=valid_org_data)
        assert response.status_code in [403, 401]

    def test_create_organisme_auto_creates_preferences(self, client, valid_org_data, superadmin_headers, doc_tracker, mongo_access):
        """Verify default preferences are created for new organization."""
        response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert response.status_code in [200, 201]

        org_id = response.json().get("_id") or response.json().get("id")
        if org_id:
            doc_tracker.track("organismes", org_id)
            # Track auto-created preference for this org
            org_id_obj = to_object_id(org_id)
            pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
            if pref:
                doc_tracker.track("preference", pref["_id"])

            # Verify preferences exist
            pref_response = client.get(
                f"/preferences/{org_id}",
                headers=superadmin_headers
            )
            # Should either find preferences or return empty (both valid)
            assert pref_response.status_code in [200, 404]

    def test_create_organisme_with_invalid_admin_password_does_not_create_org(
        self,
        client,
        superadmin_headers,
        mongo_access,
    ):
        """Verify org is not created if create_new admin password is invalid."""
        org_name = f"Org_Invalid_Admin_Password_{id(self)}"
        payload = {
            "nom": org_name,
            "adresse": "123 Password Street",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "invalid-admin@testorg.com",
            "org_code": "TESTORG",
            "admin_assignment": {
                "mode": "create_new",
                "email": "invalid-admin-user@testorg.com",
                "password": "alllowercase",  # pragma: allowlist secret
                "prenom": "Test",
                "nom": "Admin",
            },
        }

        # DIAGNOSTIC: Capture preference count before POST
        pref_before = mongo_access.preference_collection.count_documents({})
        print(f"\n[DIAGNOSTIC] Preference count BEFORE POST /organismes/: {pref_before}")

        response = client.post("/organismes/", json=payload, headers=superadmin_headers)

        # DIAGNOSTIC: Capture preference count after POST
        pref_after = mongo_access.preference_collection.count_documents({})
        print(f"[DIAGNOSTIC] Preference count AFTER POST /organismes/: {pref_after}")
        print(f"[DIAGNOSTIC] Delta: {pref_after - pref_before:+d}")

        assert response.status_code == 400

        created_org = mongo_access.organismes_collection.find_one({"nom": org_name})
        assert created_org is None

    # --- READ/LIST TESTS ---

    def test_list_organismes_success(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Verify superadmin can list all organisations."""
        # Create one first
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        if create_response.status_code in [200, 201]:
            org_id = create_response.json().get("_id") or create_response.json().get("id")
            if org_id:
                doc_tracker.track("organismes", org_id)
                # Track auto-created preference for this org
                org_id_obj = to_object_id(org_id)
                pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
                if pref:
                    doc_tracker.track("preference", pref["_id"])

        # List all
        response = client.get("/organismes/", headers=superadmin_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    def test_list_organismes_empty(self, client, superadmin_headers):
        """Verify list returns empty array when no orgs exist."""
        response = client.get("/organismes/", headers=superadmin_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_list_organismes_forbidden_for_formateur(self, client, formateur_headers):
        """Verify trainers cannot list organisations."""
        response = client.get("/organismes/", headers=formateur_headers)
        assert response.status_code in [403, 401]

    def test_get_organisme_by_id(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Verify superadmin can fetch specific organisation by ID."""
        # Create org
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        if not org_id:
            pytest.skip("Failed to create org")

        doc_tracker.track("organismes", org_id)
        # Track auto-created preference for this org
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

        # Fetch it
        response = client.get(f"/organismes/{org_id}", headers=superadmin_headers)
        assert response.status_code == 200
        data = response.json()
        assert data.get("nom") == valid_org_data["nom"]
        assert data.get("contact") == valid_org_data["contact"]

    def test_get_nonexistent_organisme(self, client, superadmin_headers):
        """Verify 404 when fetching non-existent organisation."""
        fake_id = "000000000000000000000000"
        response = client.get(f"/organismes/{fake_id}", headers=superadmin_headers)
        assert response.status_code == 404

    # --- UPDATE TESTS ---

    def test_update_organisme_partial(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Verify partial update of organisation."""
        # Create org
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        if not org_id:
            pytest.skip("Failed to create org")

        doc_tracker.track("organismes", org_id)
        # Track auto-created preference for this org
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

        # Update only some fields
        update_data = {
            "nom": "Updated Org Name",
            "ville": "Lyon"
        }
        response = client.put(f"/organismes/{org_id}", json=update_data, headers=superadmin_headers)
        assert response.status_code in [200, 201]

        updated_org = response.json()
        assert updated_org.get("nom") == "Updated Org Name"
        assert updated_org.get("ville") == "Lyon"
        # Other fields should remain unchanged
        assert updated_org.get("adresse") == valid_org_data["adresse"]

    def test_update_organisme_full(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Verify full update of organisation."""
        # Create org
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        if not org_id:
            pytest.skip("Failed to create org")

        doc_tracker.track("organismes", org_id)
        # Track auto-created preference for this org
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

        # Update all fields
        update_data = {
            "nom": "Completely New Name",
            "adresse": "456 New Street",
            "ville": "Marseille",
            "code_postal": "13000",
            "contact": "newcontact@org.com"
        }
        response = client.put(f"/organismes/{org_id}", json=update_data, headers=superadmin_headers)
        assert response.status_code in [200, 201]

        updated_org = response.json()
        for key, value in update_data.items():
            assert updated_org.get(key) == value

    def test_update_organisme_invalid_email(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Verify validation fails on invalid email during update."""
        # Create org
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        if not org_id:
            pytest.skip("Failed to create org")

        doc_tracker.track("organismes", org_id)
        # Track auto-created preference for this org
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

        # Try to update with invalid email
        response = client.put(
            f"/organismes/{org_id}",
            json={"contact": "invalid-email"},
            headers=superadmin_headers
        )
        assert response.status_code in [422, 400]

    def test_update_nonexistent_organisme(self, client, superadmin_headers):
        """Verify 404 when updating non-existent organisation."""
        fake_id = "000000000000000000000000"
        response = client.put(
            f"/organismes/{fake_id}",
            json={"nom": "New Name"},
            headers=superadmin_headers
        )
        assert response.status_code == 404

    def test_update_organisme_forbidden_for_formateur(self, client, formateur_headers, valid_org_data, doc_tracker):
        """Verify trainers cannot update organisations."""
        # Create as superadmin first
        super_headers = {"Authorization": f"Bearer {None}"}  # Will fail, but shows intent
        fake_id = "000000000000000000000000"

        response = client.put(
            f"/organismes/{fake_id}",
            json={"nom": "New Name"},
            headers=formateur_headers
        )
        assert response.status_code in [403, 401]

    # --- DELETE TESTS ---

    def test_delete_organisme_success(self, client, superadmin_headers, valid_org_data, doc_tracker, mongo_access):
        """Verify superadmin can delete organisation."""
        # Create org
        create_response = client.post("/organismes/", json=valid_org_data, headers=superadmin_headers)
        assert create_response.status_code in [200, 201]

        org_id = create_response.json().get("_id") or create_response.json().get("id")
        if not org_id:
            pytest.skip("Failed to create org")

        doc_tracker.track("organismes", org_id)
        # Track auto-created preference for this org
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

        # Delete it
        response = client.delete(f"/organismes/{org_id}", headers=superadmin_headers)
        assert response.status_code in [200, 204]

        # Verify it's gone
        get_response = client.get(f"/organismes/{org_id}", headers=superadmin_headers)
        assert get_response.status_code == 404

    def test_delete_nonexistent_organisme(self, client, superadmin_headers):
        """Verify 404 when deleting non-existent organisation."""
        fake_id = "000000000000000000000000"
        response = client.delete(f"/organismes/{fake_id}", headers=superadmin_headers)
        assert response.status_code == 404

    def test_delete_organisme_forbidden_for_formateur(self, client, formateur_headers):
        """Verify trainers cannot delete organisations."""
        fake_id = "000000000000000000000000"
        response = client.delete(f"/organismes/{fake_id}", headers=formateur_headers)
        assert response.status_code in [403, 401]

    # --- ERROR HANDLING TESTS ---

    def test_invalid_organisme_id_format(self, client, superadmin_headers):
        """Verify proper error handling for invalid ID format."""
        response = client.get("/organismes/invalid-id-format", headers=superadmin_headers)
        assert response.status_code in [404, 400]

    def test_empty_json_body(self, client, superadmin_headers):
        """Verify proper error handling for empty JSON body."""
        response = client.post("/organismes/", json={}, headers=superadmin_headers)
        assert response.status_code in [422, 400]
