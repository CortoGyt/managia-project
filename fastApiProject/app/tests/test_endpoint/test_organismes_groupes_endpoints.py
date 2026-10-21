import pytest
from app.utils.id_utils import to_object_id


@pytest.mark.organisations
class TestOrganismeGroupes:
    """Ajout, lecture et suppression d'un groupe depuis les routes /organismes/{id}/groups."""

    @pytest.fixture(autouse=True)
    def setup_test_org(self, client, login_tokens, doc_tracker, mongo_access):
        """Crée un organisme principal pour le test."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        org_data = {
            "nom": "Main Test Org",
            "adresse": "101 Root Street",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "admin@testorg.com",
            "org_code": "TESTORG"
        }
        response = client.post("/organismes", json=org_data, headers=headers)
        if response.status_code in [200, 201]:
            data = response.json()
            self.test_org_id = data.get("id") or data.get("_id")
            doc_tracker.track("organismes", self.test_org_id)

            # Suivi de la préférence créée automatiquement, via conversion en ObjectId
            org_id_obj = to_object_id(self.test_org_id)
            pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
            if pref:
                doc_tracker.track("preference", pref["_id"])
        else:
            # Repli si l'organisme existe déjà ou si la création a échoué
            self.test_org_id = "000000000000000000000000"

    def test_group_management_flow(self, client, login_tokens):
        """Teste l'ajout puis la suppression d'un groupe dans un organisme."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        # 1. Ajout du groupe
        group_res = client.post(
            f"/organismes/{self.test_org_id}/groups",
            json={"name": "Beta Group", "organism_id": self.test_org_id},
            headers=headers
        )
        assert group_res.status_code in [200, 201]

        # 2. Récupération des groupes
        get_res = client.get(f"/organismes/{self.test_org_id}/groups", headers=headers)
        assert get_res.status_code == 200
        found_beta_group = False
        for g in get_res.json():
            if g.get("name") == "Beta Group":
                found_beta_group = True
                break
        assert found_beta_group

        # 3. Suppression du groupe
        del_res = client.delete(
            f"/organismes/{self.test_org_id}/groups/Beta Group",
            headers=headers
        )
        assert del_res.status_code in [200, 204]
