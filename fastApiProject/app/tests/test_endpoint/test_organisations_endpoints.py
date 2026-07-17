import pytest

@pytest.mark.organisations
class TestOrganisationLifecycle:
    """Complete lifecycle tests for Organizations and Groups."""

    @pytest.fixture(autouse=True)
    def setup_test_org(self, client, login_tokens, doc_tracker, mongo_access):
        """Creates a primary organization for all retrieval/update tests."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        org_data = {
            "nom": "Main Test Org",
            "adresse": "101 Root Street",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "admin@testorg.com"
        }
        response = client.post("/organismes", json=org_data, headers=headers)
        if response.status_code in [200, 201]:
            data = response.json()
            self.test_org_id = data.get("id") or data.get("_id")
            doc_tracker.track("organismes", self.test_org_id)

            # Track auto-created preference using ObjectId conversion
            from app.utils.id_utils import to_object_id
            org_id_obj = to_object_id(self.test_org_id)
            print(f"[FIXTURE] Converted org_id to ObjectId: {org_id_obj}")
            pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
            print(f"[FIXTURE] Preference found: {bool(pref)}")
            if pref:
                doc_tracker.track("preference", pref["_id"])
                print(f"[FIXTURE] Tracked preference: {pref['_id']}")
        else:
            # Fallback if already exists or creation failed
            self.test_org_id = "000000000000000000000000"

    # --- CREATION & SECURITY ---

    def test_create_org_as_superadmin(self, client, login_tokens, doc_tracker, mongo_access):
        """Verify superadmin can create new organizations."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        new_org = {
            "nom": f"Org_{id(self)}",
            "adresse": "Street", "ville": "City", "code_postal": "123", "contact": "c@c.com"
        }
        response = client.post("/organismes", json=new_org, headers=headers)
        assert response.status_code in [200, 201]
        org_id = response.json().get("id") or response.json().get("_id")
        print(f"\n=== DIAGNOSTIC TRACE ===")
        print(f"1. org_id from response: type={type(org_id).__name__}, value={org_id}")

        # Convert org_id to ObjectId (same as preferences_crud.py line 56)
        from app.utils.id_utils import to_object_id
        org_id_obj = to_object_id(org_id)
        print(f"2. org_id converted to ObjectId: {org_id_obj}")

        doc_tracker.track("organismes", org_id)

        # Query for auto-created preference using ObjectId (as stored in DB)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        print(f"3. preference found: {bool(pref)}")
        print(f"=== END DIAGNOSTIC ===\n")

        if pref:
            doc_tracker.track("preference", pref["_id"])

    def test_create_org_forbidden_for_trainer(self, client, login_tokens):
        """Verify trainers (formateurs) are blocked from creating organizations."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        response = client.post("/organismes", json={"nom": "Forbidden Org"}, headers=headers)
        assert response.status_code in [403, 401]

    # --- RETRIEVAL & UPDATES ---

    def test_get_all_organisations(self, client, login_tokens):
        """Ensure the list of organizations is accessible to staff."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/organismes", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)
        assert len(response.json()) >= 1

    def test_update_organisation(self, client, login_tokens):
        """Test partial updates to an organization."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        update_data = {"nom": "Revised Org Name", "ville": "Lyon"}

        response = client.put(f"/organismes/{self.test_org_id}", json=update_data, headers=headers)
        assert response.status_code in [200, 204]

    # --- GROUP MANAGEMENT ---

    def test_group_management_flow(self, client, login_tokens):
        """Tests adding and then removing a group from an organization."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # 1. Add Group
        group_res = client.post(
            f"/organismes/{self.test_org_id}/groups",
            json={"name": "Beta Group", "organism_id": self.test_org_id},
            headers=headers
        )
        assert group_res.status_code in [200, 201]

        # 2. Get Groups
        get_res = client.get(f"/organismes/{self.test_org_id}/groups", headers=headers)
        assert get_res.status_code == 200
        assert any(g.get("name") == "Beta Group" for g in get_res.json())

        # 3. Delete Group
        del_res = client.delete(
            f"/organismes/{self.test_org_id}/groups/Beta Group",
            headers=headers
        )
        assert del_res.status_code in [200, 204]

    # --- DELETION ---

    def test_delete_nonexistent_returns_404(self, client, login_tokens):
        """Ensure proper error handling for missing resources."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        fake_id = "507f1f77bcf86cd799439011"
        response = client.delete(f"/organismes/{fake_id}", headers=headers)
        assert response.status_code == 404
