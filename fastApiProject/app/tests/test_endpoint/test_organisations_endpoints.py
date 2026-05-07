import pytest

@pytest.mark.organisations
class TestOrganisationLifecycle:
    """Complete lifecycle tests for Organizations and Groups."""

    @pytest.fixture(autouse=True)
    def setup_test_org(self, client, login_tokens, doc_tracker):
        """Creates a primary organization for all retrieval/update tests."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        org_data = {
            "nom": "Main Test Org",
            "adresse": "101 Root Street",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "admin@testorg.com"
        }
        response = client.post("/organisations", json=org_data, headers=headers)
        if response.status_code in [200, 201]:
            data = response.json()
            self.test_org_id = data.get("id") or data.get("_id")
            doc_tracker.suivre("organismes", self.test_org_id)
        else:
            # Fallback if already exists or creation failed
            self.test_org_id = "000000000000000000000000" 

    # --- CREATION & SECURITY ---

    def test_create_org_as_superadmin(self, client, login_tokens, doc_tracker):
        """Verify superadmin can create new organizations."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        new_org = {
            "nom": f"Org_{id(self)}",
            "adresse": "Street", "ville": "City", "code_postal": "123", "contact": "c@c.com"
        }
        response = client.post("/organisations", json=new_org, headers=headers)
        assert response.status_code in [200, 201]
        doc_tracker.suivre("organismes", response.json().get("id") or response.json().get("_id"))

    def test_create_org_forbidden_for_trainer(self, client, login_tokens):
        """Verify trainers (formateurs) are blocked from creating organizations."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        response = client.post("/organisations", json={"nom": "Forbidden Org"}, headers=headers)
        assert response.status_code in [403, 401]

    # --- RETRIEVAL & UPDATES ---

    def test_get_all_organisations(self, client, login_tokens):
        """Ensure the list of organizations is accessible to staff."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/organisations", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)
        assert len(response.json()) >= 1

    def test_update_organisation(self, client, login_tokens):
        """Test partial updates to an organization."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        update_data = {"nom": "Revised Org Name", "ville": "Lyon"}
        
        response = client.put(f"/organisations/{self.test_org_id}", json=update_data, headers=headers)
        assert response.status_code in [200, 204]

    # --- GROUP MANAGEMENT ---

    def test_group_management_flow(self, client, login_tokens):
        """Tests adding and then removing a group from an organization."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        
        # 1. Add Group
        group_res = client.post(
            f"/organisations/{self.test_org_id}/groups", 
            json={"name": "Beta Group"}, 
            headers=headers
        )
        assert group_res.status_code in [200, 201]

        # 2. Get Groups
        get_res = client.get(f"/organisations/{self.test_org_id}/groups", headers=headers)
        assert get_res.status_code == 200
        assert any(g.get("name") == "Beta Group" for g in get_res.json())

        # 3. Delete Group
        del_res = client.delete(
            f"/organisations/{self.test_org_id}/groups/Beta Group", 
            headers=headers
        )
        assert del_res.status_code in [200, 204]

    # --- DELETION ---

    def test_delete_nonexistent_returns_404(self, client, login_tokens):
        """Ensure proper error handling for missing resources."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        fake_id = "507f1f77bcf86cd799439011"
        response = client.delete(f"/organisations/{fake_id}", headers=headers)
        assert response.status_code == 404