"""Tests de l'endpoint de création des modèles IA : réservée au SuperAdmin, corps validé."""

import pytest


@pytest.mark.models
class TestEndpointsDesModeles:
    """Tests de POST /models/ (ajout d'une configuration de modèle IA)."""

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
        assert response.status_code == 403

    def test_creation_refusee_si_des_champs_obligatoires_manquent(self, client, tokens_de_connexion):
        """Les champs obligatoires manquants renvoient une erreur de validation 422."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.post("/models/", json={"name": "Incomplete"}, headers=headers)
        assert response.status_code == 422
