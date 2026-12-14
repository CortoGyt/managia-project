"""
Tests d'endpoints API pour la fonctionnalité des préférences.
Teste les endpoints GET et PUT pour la gestion des préférences.
"""

from datetime import datetime, timezone

import pytest
from app.crud.preferences_crud import preferences_crud


@pytest.mark.preferences
class TestEndpointsDesPreferences:
    """Suite de tests pour les endpoints API de préférences."""

    def test_superadmin_lit_les_preferences(self, client, headers_superadmin, id_organisme_de_test, mongo_access, suivi_documents):
        """GET renvoie la liste des modèles autorisés enregistrée pour l'organisme."""
        result = mongo_access.preference_collection.insert_one({
            "organism_id": id_organisme_de_test,
            "allowed_models": ["mistral-small", "gpt-4o-mini"],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })
        suivi_documents.suivre_document("preference", result.inserted_id)

        response = client.get(
            f"/organismes/{id_organisme_de_test}/preferences",
            headers=headers_superadmin
        )

        assert response.status_code == 200
        data = response.json()
        assert data["organism_id"] == str(id_organisme_de_test)
        assert data["allowed_models"] == ["mistral-small", "gpt-4o-mini"]

    def test_superadmin_modifie_les_preferences(self, client, headers_superadmin, id_organisme_de_test, mongo_access, suivi_documents):
        """Après un PUT, les modèles autorisés lus via le cache sont les nouveaux : la route a bien
        invalidé le cache, rempli avant la modification."""
        org_id = str(id_organisme_de_test)
        new_models = ["mistral-small", "dall-e-3"]

        # Remplit le cache avec les valeurs par défaut (différentes de la nouvelle liste)
        assert preferences_crud.obtenir_modeles_autorises_organisme_sync(org_id) != new_models

        response = client.put(
            f"/organismes/{org_id}/preferences",
            json={"allowed_models": new_models},
            headers=headers_superadmin
        )
        assert response.status_code == 200
        assert response.json()["allowed_models"] == new_models
        preference = mongo_access.preference_collection.find_one({"organism_id": id_organisme_de_test})
        suivi_documents.suivre_document("preference", preference["_id"])

        assert preferences_crud.obtenir_modeles_autorises_organisme_sync(org_id) == new_models

    def test_modification_refusee_pour_un_modele_invalide(self, client, headers_superadmin, id_organisme_de_test):
        """Test de PUT preferences avec un ID de modèle invalide."""
        response = client.put(
            f"/organismes/{id_organisme_de_test}/preferences",
            json={"allowed_models": ["invalid-model-xyz"]},
            headers=headers_superadmin
        )

        # Doit rejeter le modèle invalide
        assert response.status_code == 400

    def test_modification_refusee_a_un_non_admin(self, client, formateur_headers, id_organisme_de_test):
        """Test de PUT preferences pour un utilisateur non-admin (doit échouer)."""
        response = client.put(
            f"/organismes/{id_organisme_de_test}/preferences",
            json={"allowed_models": ["mistral"]},
            headers=formateur_headers
        )

        assert response.status_code == 403
