import pytest
from app.utils.id_utils import to_object_id


@pytest.mark.organisations
class TestOrganisationLifecycle:
    """Tests du cycle de vie complet des Organismes et des Groupes."""

    @pytest.fixture(autouse=True)
    def setup_test_org(self, client, login_tokens, doc_tracker, mongo_access):
        """Crée un organisme principal pour tous les tests de récupération/mise à jour."""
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

    # --- CRÉATION ET SÉCURITÉ ---

    def test_create_org_as_superadmin(self, client, login_tokens, doc_tracker, mongo_access):
        """Vérifie que le superadmin peut créer de nouveaux organismes."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        new_org = {
            "nom": f"Org_{id(self)}",
            "adresse": "Street", "ville": "City", "code_postal": "123", "contact": "c@c.com",
            "org_code": "TESTORG"
        }
        response = client.post("/organismes", json=new_org, headers=headers)
        assert response.status_code in [200, 201]
        org_id = response.json().get("id") or response.json().get("_id")
        doc_tracker.track("organismes", org_id)

        # Suivi de la préférence créée automatiquement, via conversion en ObjectId
        org_id_obj = to_object_id(org_id)
        pref = mongo_access.preference_collection.find_one({"organism_id": org_id_obj})
        if pref:
            doc_tracker.track("preference", pref["_id"])

    def test_create_org_forbidden_for_trainer(self, client, login_tokens):
        """Vérifie que les formateurs sont bloqués lors de la création d'organismes."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        response = client.post("/organismes", json={"nom": "Forbidden Org"}, headers=headers)
        assert response.status_code in [403, 401]

    # --- RÉCUPÉRATION ET MISES À JOUR ---

    def test_get_all_organisations(self, client, login_tokens):
        """Vérifie que la liste des organismes est accessible au personnel."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/organismes", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)
        assert len(response.json()) >= 1

    def test_update_organisation(self, client, login_tokens):
        """Test des mises à jour partielles d'un organisme."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        update_data = {"nom": "Revised Org Name", "ville": "Lyon"}

        response = client.put(f"/organismes/{self.test_org_id}", json=update_data, headers=headers)
        assert response.status_code in [200, 204]

    # --- GESTION DES GROUPES ---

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

    # --- SUPPRESSION ---

    def test_delete_nonexistent_returns_404(self, client, login_tokens):
        """Vérifie la bonne gestion des erreurs pour les ressources manquantes."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        fake_id = "507f1f77bcf86cd799439011"
        response = client.delete(f"/organismes/{fake_id}", headers=headers)
        assert response.status_code == 404
