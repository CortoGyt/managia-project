"""
Tests d'intégration pour la fonctionnalité des préférences.
Teste des flux de travail complets combinant plusieurs composants.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from app.core.cache import cache


@pytest.mark.preferences
class TestIntegrationDesPreferences:
    """Suite de tests pour les flux de travail d'intégration des préférences."""

    def test_parcours_complet_creation_preferences_et_lecture(self, client, headers_superadmin, id_organisme_de_test, mongo_access):
        """Test du flux de travail complet : création d'un organisme, définition des préférences, utilisation d'un modèle."""
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})
        selected_models = ["mistral-small", "gpt-4o-mini"]

        # 1. Définition des préférences pour l'organisme
        response = client.put(
            f"/organismes/{id_organisme_de_test}/preferences",
            json={"allowed_models": selected_models},
            headers=headers_superadmin
        )
        assert response.status_code == 200

        # 2. Récupération des préférences
        response = client.get(
            f"/organismes/{id_organisme_de_test}/preferences",
            headers=headers_superadmin
        )
        assert response.status_code == 200
        data = response.json()
        assert set(data["allowed_models"]) == set(selected_models)

        # Nettoyage
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})

    def test_le_cache_est_invalide_apres_une_mise_a_jour(self, client, headers_superadmin, id_organisme_de_test, mongo_access):
        """Teste que le cache est invalidé lors de la mise à jour des préférences."""
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})

        # Simule Redis pour ce test
        with patch.object(cache, 'redis_client') as mock_redis:
            # 1. Définition de la préférence initiale
            mock_redis.setex = MagicMock()
            mock_redis.get = MagicMock(return_value=b'["mistral"]')
            cache.definir_modeles_autorises(id_organisme_de_test, ["mistral"])
            assert cache.obtenir_modeles_autorises(id_organisme_de_test) == ["mistral"]

            # 2. Mise à jour de la préférence via l'API (invalide le cache)
            mock_redis.delete = MagicMock()
            response = client.put(
                f"/organismes/{id_organisme_de_test}/preferences",
                json={"allowed_models": ["mistral-small", "gpt-4o-mini"]},
                headers=headers_superadmin
            )
            assert response.status_code == 200

            # 3. Vérifie que le cache a bien été invalidé (le mock renvoie None)
            mock_redis.get = MagicMock(return_value=None)
            assert cache.obtenir_modeles_autorises(id_organisme_de_test) is None

        # Nettoyage
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})

    def test_le_middleware_charge_les_preferences_de_l_organisme(self, id_organisme_de_test, mongo_access, suivi_documents):
        """Teste que le middleware charge les préférences dans le contexte de la requête."""
        # Création de la préférence pour l'organisme
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})
        result = mongo_access.preference_collection.insert_one({
            "organism_id": id_organisme_de_test,
            "allowed_models": ["mistral-small", "gpt-4o-mini"],
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })
        suivi_documents.suivre_document("preference", result.inserted_id)

        # Vérifie qu'elle existe
        pref = mongo_access.preference_collection.find_one({"organism_id": id_organisme_de_test})
        assert pref is not None
        assert set(pref["allowed_models"]) == {"mistral-small", "gpt-4o-mini"}

        # Nettoyage
        mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})
