"""Tests des endpoints des modèles IA : liste des modèles actifs et liste complète, création réservée
au SuperAdmin."""

import pytest


@pytest.mark.models
class TestEndpointsDesModeles:
    """Tests des endpoints /models (gestion de la configuration des modèles IA)."""

    def test_modeles_actifs_refuses_sans_connexion(self, client):
        """La liste des modèles actifs exige un compte connecté."""
        response = client.get("/models/active")
        assert response.status_code == 401

    def test_un_formateur_lit_les_modeles_actifs(self, client, tokens_de_connexion):
        """Un compte connecté (tous rôles) peut lire la liste des modèles actifs."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}
        response = client.get("/models/active", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_modeles_actifs_filtres_par_type(self, client, tokens_de_connexion):
        """Les modèles actifs peuvent être filtrés par type."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}
        for model_type in ["text", "image", "video"]:
            response = client.get(f"/models/active/{model_type}", headers=headers)
            assert response.status_code == 200
            assert isinstance(response.json(), list)

    def test_liste_complete_refusee_sans_droits_admin(self, client):
        """La liste complète des modèles nécessite une authentification Admin/SuperAdmin."""
        response = client.get("/models/")
        assert response.status_code in [401, 403]

    def test_superadmin_lit_la_liste_complete(self, client, tokens_de_connexion):
        """Le SuperAdmin peut récupérer la liste complète des modèles."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.get("/models/", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_admin_lit_la_liste_complete(self, client, tokens_de_connexion):
        """L'Admin peut récupérer la liste complète des modèles."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}
        response = client.get("/models/", headers=headers)
        assert response.status_code == 200

    def test_creation_de_modele_reservee_au_superadmin(self, client, tokens_de_connexion):
        """Seul le SuperAdmin peut ajouter une nouvelle configuration de modèle."""
        payload = {
            "name": "Test Model",
            "provider": "openai",
            "model_id": "gpt-test",
            "model_path": "gpt-test",
            "endpoint": "https://api.openai.com/v1",
            "type": "text",
            "is_active": False,
            "options": {}
        }
        # L'Admin devrait se voir refuser l'accès
        entetes_admin = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}
        response = client.post("/models/", json=payload, headers=entetes_admin)
        assert response.status_code in [401, 403]

    def test_superadmin_cree_une_configuration_de_modele(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        """Le SuperAdmin peut créer une configuration de modèle ; elle est nettoyée après le test."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        payload = {
            "name": "CI Test Model",
            "provider": "test-provider",
            "model_id": "ci-test-model-001",
            "model_path": "ci-test-model-001",
            "endpoint": "https://api.test-provider.example/v1",
            "type": "text",
            "is_active": False,
            "options": {}
        }
        response = client.post("/models/", json=payload, headers=headers)
        assert response.status_code == 201
        data = response.json()
        assert "id" in data

        model_id = data["id"]
        suivi_documents.suivre_document("modeles_config", model_id)

    def test_creation_refusee_si_des_champs_obligatoires_manquent(self, client, tokens_de_connexion):
        """Les champs obligatoires manquants renvoient une erreur de validation 422."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.post("/models/", json={"name": "Incomplete"}, headers=headers)
        assert response.status_code == 422
