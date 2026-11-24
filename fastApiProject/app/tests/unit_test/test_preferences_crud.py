"""
Tests de la couche CRUD pour la fonctionnalité des préférences.
Teste les opérations en base de données sur les documents de préférence.
"""

from datetime import datetime, timezone

import pytest
from app.crud.preferences_crud import preferences_crud


@pytest.mark.preferences
class TestCrudDesPreferences:
    """Suite de tests pour les opérations CRUD sur les préférences."""

    def test_creation_d_une_preference(self, mongo_access, test_org_id):
        """Test de création d'un nouveau document de préférence."""
        models = ["mistral-small", "gpt-4o-mini"]

        # Nettoyage préalable
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

        result = preferences_crud.creer_ou_mettre_a_jour_preference(test_org_id, models)

        assert result is not None
        assert result["organism_id"] == str(test_org_id)
        assert result["allowed_models"] == models
        assert "created_at" in result
        assert "updated_at" in result

        # Nettoyage
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

    def test_modification_d_une_preference_existante(self, mongo_access, test_org_id, doc_tracker):
        """Test de mise à jour d'un document de préférence existant."""
        # Création de la préférence initiale
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})
        initial_models = ["mistral"]
        pref_result = mongo_access.preference_collection.insert_one({
            "organism_id": test_org_id,
            "allowed_models": initial_models,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })
        doc_tracker.suivre_document("preference", pref_result.inserted_id)

        # Mise à jour de la préférence
        updated_models = ["mistral-small", "gpt-4o-mini", "dall-e-3"]
        result = preferences_crud.creer_ou_mettre_a_jour_preference(test_org_id, updated_models)

        assert result["allowed_models"] == updated_models

        # Nettoyage
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

    def test_lecture_d_une_preference_inexistante(self, mongo_access, test_org_id):
        """Test de récupération d'une préférence inexistante."""
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

        result = preferences_crud.obtenir_preference(test_org_id)

        assert result is None

    @pytest.mark.asyncio
    async def test_modeles_autorises_par_defaut_si_absents(self, mongo_access, test_org_id):
        """Test que la récupération des modèles autorisés renvoie les valeurs par défaut si absentes."""
        mongo_access.preference_collection.delete_one({"organism_id": test_org_id})

        # Devrait renvoyer les valeurs par défaut de la configuration
        result = await preferences_crud.obtenir_modeles_autorises_organisme(test_org_id)

        assert result is not None
        assert isinstance(result, list)
        assert len(result) > 0
