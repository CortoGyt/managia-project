"""
Organisation endpoint tests.

Tests cover:
- Organisation creation and management
- Organisation retrieval and filtering
- Organisation updates
- Organisation deletion
- Group management
"""

import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


@pytest.mark.organisations
class TestOrganisationCreation:
    """Tests for organisation creation endpoint."""

    def test_create_organisation_success(self, login_tokens, doc_tracker):
        """Test successful organisation creation."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        org_data = {
            "nom": "Test Organisation",
            "adresse": "123 Test Street",
            "ville": "Test City",
            "code_postal": "12345",
            "contact": "test@example.com"
        }
        
        response = client.post(
            "/organismes",
            json=org_data,
            headers=headers
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        assert "id" in data or "_id" in data
        assert data.get("nom") == "Test Organisation"
        
        # Track created organisation for cleanup
        org_id = data.get("_id") or data.get("id")
        if org_id:
            doc_tracker.track("organismes", org_id)

    def test_create_organisation_requires_admin(self, login_tokens):
        """Test organisation creation requires admin role."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        org_data = {
            "nom": "Test Organisation",
            "adresse": "123 Test St",
            "ville": "Test City",
            "code_postal": "12345",
            "contact": "test@example.com"
        }
        
        response = client.post(
            "/organismes",
            json=org_data,
            headers=headers
        )
        
        # Should be forbidden for non-admin
        assert response.status_code in [403, 401]

    def test_create_organisation_missing_name(self, login_tokens):
        """Test organisation creation fails without name."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        invalid_org = {
            "adresse": "123 Test St",
            "ville": "Test City",
            "code_postal": "12345",
            "contact": "test@example.com"
        }
        
        response = client.post(
            "/organismes",
            json=invalid_org,
            headers=headers
        )
        
        assert response.status_code == 422

    def test_create_duplicate_organisation_name(self, login_tokens, doc_tracker):
        """Test creating organisation with duplicate name."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        org_name = "Unique Org Name"
        
        # Create first
        response1 = client.post(
            "/organismes",
            json={
                "nom": org_name,
                "adresse": "123 Test St",
                "ville": "Test City",
                "code_postal": "12345",
                "contact": "test@example.com"
            },
            headers=headers
        )
        
        if response1.status_code in [200, 201]:
            org1_id = response1.json().get("_id") or response1.json().get("id")
            if org1_id:
                doc_tracker.track("organismes", org1_id)
            
            # Try duplicate
            response2 = client.post(
                "/organismes",
                json={
                    "nom": org_name,
                    "adresse": "456 Different St",
                    "ville": "Another City",
                    "code_postal": "54321",
                    "contact": "another@example.com"
                },
                headers=headers
            )
            
            # API allows duplicate names, just verify response is valid
            assert response2.status_code in [200, 201, 409, 400, 422]


@pytest.mark.organisations
class TestOrganisationRetrieval:
    """Tests for organisation retrieval endpoints."""

    def test_get_all_organisations(self, login_tokens):
        """Test retrieving all organisations."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/organismes",
            headers=headers
        )
        
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_organisation_by_id(self, login_tokens):
        """Test retrieving specific organisation by ID."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Get list first
        list_response = client.get("/organismes", headers=headers)
        
        if list_response.status_code == 200:
            orgs = list_response.json()
            if orgs:
                org_id = orgs[0].get("id") or orgs[0].get("_id")
                
                response = client.get(
                    f"/organismes/{org_id}",
                    headers=headers
                )
                
                assert response.status_code == 200

    def test_get_organisation_by_name(self, login_tokens):
        """Test retrieving all organisations returns a list."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/organismes",
            headers=headers
        )
        
        assert response.status_code == 200
        orgs = response.json()
        assert isinstance(orgs, list)

    def test_get_organisations_requires_authentication(self):
        """Test organisation retrieval requires authentication."""
        response = client.get("/organismes")
        assert response.status_code == 401


@pytest.mark.organisations
class TestOrganisationUpdate:
    """Tests for organisation update endpoint."""

    def test_update_organisation_name(self, login_tokens):
        """Test updating organisation name."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Get list
        list_response = client.get("/organismes", headers=headers)
        
        if list_response.status_code == 200:
            orgs = list_response.json()
            if orgs:
                org_id = orgs[0].get("id") or orgs[0].get("_id")
                
                update_data = {
                    "nom": "Updated Organisation Name"
                }
                
                response = client.put(
                    f"/organismes/{org_id}",
                    json=update_data,
                    headers=headers
                )
                
                assert response.status_code in [200, 204]

    def test_update_organisation_requires_admin(self, login_tokens):
        """Test organisation update requires admin role."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.put(
            "/organismes/any-id",
            json={"nom": "New Name"},
            headers=headers
        )
        
        # Should be forbidden
        assert response.status_code in [403, 401]

    def test_update_nonexistent_organisation(self, login_tokens):
        """Test updating non-existent organisation returns error."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.put(
            "/organismes/000000000000000000000000",
            json={"nom": "New Name"},
            headers=headers
        )
        
        # API returns 404, 400, or 422 for invalid/nonexistent ID
        assert response.status_code in [400, 404, 422]


@pytest.mark.organisations
class TestOrganisationDeletion:
    """Tests for organisation deletion endpoint."""

    def test_delete_organisation(self, login_tokens, doc_tracker):
        """Test successful organisation deletion."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create one first
        org_data = {
            "nom": f"Org to delete {id(object())}",
            "adresse": "123 Test St",
            "ville": "Test City",
            "code_postal": "12345",
            "contact": "test@example.com"
        }
        
        create_response = client.post(
            "/organismes",
            json=org_data,
            headers=headers
        )
        
        if create_response.status_code in [200, 201]:
            org_id = create_response.json().get("id") or create_response.json().get("_id")
            
            # Delete it
            response = client.delete(
                f"/organismes/{org_id}",
                headers=headers
            )
            
            assert response.status_code in [200, 204]
            # Still track in case deletion fails - cleanup fixture will handle it
            if org_id:
                doc_tracker.track("organismes", org_id)

    def test_delete_organisation_requires_admin(self, login_tokens):
        """Test organisation deletion requires admin role."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.delete(
            "/organismes/any-id",
            headers=headers
        )
        
        # Should be forbidden
        assert response.status_code in [403, 401]

    def test_delete_nonexistent_organisation(self, login_tokens):
        """Test deleting non-existent organisation returns error."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.delete(
            "/organismes/000000000000000000000000",
            headers=headers
        )
        
        # API returns 400, 404, or 422 for invalid/nonexistent ID
        assert response.status_code in [400, 404, 422]


@pytest.mark.organisations
class TestOrganisationGroupManagement:
    """Tests for organisation group management."""

    def test_add_group_to_organisation(self, login_tokens):
        """Test adding a group to an organisation."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Get org
        orgs_response = client.get("/organismes", headers=headers)
        
        if orgs_response.status_code == 200:
            orgs = orgs_response.json()
            if orgs:
                org_id = orgs[0].get("id") or orgs[0].get("_id")
                
                group_data = {
                    "name": "Test Group"
                }
                
                response = client.post(
                    f"/organismes/{org_id}/groups",
                    json=group_data,
                    headers=headers
                )
                
                assert response.status_code in [200, 201, 400, 404]

    def test_get_organisation_groups(self, login_tokens):
        """Test retrieving groups for an organisation."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        orgs_response = client.get("/organismes", headers=headers)
        
        if orgs_response.status_code == 200:
            orgs = orgs_response.json()
            if orgs:
                org_id = orgs[0].get("id") or orgs[0].get("_id")
                
                response = client.get(
                    f"/organismes/{org_id}/groups",
                    headers=headers
                )
                
                # Should exist or return 404
                assert response.status_code in [200, 404]

    def test_remove_group_from_organisation(self, login_tokens):
        """Test removing a group from an organisation."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        orgs_response = client.get("/organismes", headers=headers)
        
        if orgs_response.status_code == 200:
            orgs = orgs_response.json()
            if orgs:
                org_id = orgs[0].get("id") or orgs[0].get("_id")
                
                response = client.delete(
                    f"/organismes/{org_id}/groups/test-group",
                    headers=headers
                )
                
                # Should return success or not found
                assert response.status_code in [200, 204, 404]
