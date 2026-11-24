"""
Tests d'endpoints API pour la fonctionnalité des préférences.
Teste les endpoints GET et PUT pour la gestion des préférences.
"""

from datetime import datetime, timezone

import pytest
from app.core.cache import cache


@pytest.mark.preferences
class TestEndpointsDesPreferences:
    """Suite de tests pour les endpoints API de préférences."""

    def test_lecture_des_preferences_refusee_sans_connexion(self, client, id_organisme_de_test):
        """Test de GET preferences sans authentification."""
        response = client.get(f"/organismes/{id_organisme_de_test}/preferences")

        assert response.status_code == 401

    def test_superadmin_lit_les_preferences(self, client, headers_superadmin, id_organisme_de_test, mongo_access, suivi_documents):
        """Test de GET preferences en tant que superadmin."""
        # Nettoyage
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})

        # Création d'une préférence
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
        assert "allowed_models" in data

        # Nettoyage
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})

    def test_valeurs_par_defaut_sans_preference_enregistree(self, client, headers_superadmin, id_organisme_de_test, mongo_access):
        """Test que GET preferences renvoie les valeurs par défaut en l'absence de préférence."""
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})

        response = client.get(
            f"/organismes/{id_organisme_de_test}/preferences",
            headers=headers_superadmin
        )

        assert response.status_code == 200
        data = response.json()
        assert data["organism_id"] == str(id_organisme_de_test)
        assert "allowed_models" in data

    def test_superadmin_modifie_les_preferences(self, client, headers_superadmin, id_organisme_de_test, mongo_access):
        """Test de PUT preferences en tant que superadmin."""
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})

        new_models = ["mistral-small", "dall-e-3"]
        response = client.put(
            f"/organismes/{id_organisme_de_test}/preferences",
            json={"allowed_models": new_models},
            headers=headers_superadmin
        )

        assert response.status_code == 200
        data = response.json()
        assert data["allowed_models"] == new_models

        # Vérifie que le cache a bien été invalidé
        cache_result = cache.obtenir_modeles_autorises(id_organisme_de_test)
        assert cache_result is None

        # Nettoyage
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})

    def test_modification_refusee_pour_un_modele_invalide(self, client, headers_superadmin, id_organisme_de_test):
        """Test de PUT preferences avec un ID de modèle invalide."""
        response = client.put(
            f"/organismes/{id_organisme_de_test}/preferences",
            json={"allowed_models": ["invalid-model-xyz"]},
            headers=headers_superadmin
        )

        # Doit rejeter le modèle invalide
        assert response.status_code in [400, 422]

    def test_modification_refusee_a_un_non_admin(self, client, formateur_headers, id_organisme_de_test):
        """Test de PUT preferences pour un utilisateur non-admin (doit échouer)."""
        assert formateur_headers and "Authorization" in formateur_headers, "En-têtes formateur non disponibles"

        response = client.put(
            f"/organismes/{id_organisme_de_test}/preferences",
            json={"allowed_models": ["mistral"]},
            headers=formateur_headers
        )

        assert response.status_code == 403
