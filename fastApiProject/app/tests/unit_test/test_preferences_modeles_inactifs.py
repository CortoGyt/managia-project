"""
Tests du refus des modèles désactivés dans les préférences d'un organisme.
Les modèles sont créés dans la base de test : c'est elle qui fait foi pour l'état actif.
"""

import asyncio
import importlib
import uuid

import pytest

module = importlib.import_module("app.services.preferences_service")
service = module.preferences_service


@pytest.fixture
def modeles(mongo_access):
    """Deux modèles actifs dans la base de test, supprimés après le test."""
    suffixe = uuid.uuid4().hex[:8]
    ids = [f"modele-a-{suffixe}", f"modele-b-{suffixe}"]
    mongo_access.modeles_config_collection.insert_many([{"model_id": i, "is_active": True} for i in ids])
    yield ids
    mongo_access.modeles_config_collection.delete_many({"model_id": {"$in": ids}})


def _desactiver(mongo_access, model_id):
    mongo_access.modeles_config_collection.update_one({"model_id": model_id}, {"$set": {"is_active": False}})


@pytest.mark.preferences
class TestPreferencesModelesDesactives:
    """Un modèle désactivé ne peut pas être ajouté aux préférences, mais un modèle déjà autorisé reste accepté."""

    def test_ajout_d_un_modele_desactive_refuse(self, mongo_access, id_organisme_de_test, modeles):
        org_id = str(id_organisme_de_test)
        mongo_access.preference_collection.delete_one({"organism_id": org_id})
        _desactiver(mongo_access, modeles[1])

        with pytest.raises(ValueError, match="désactivés"):
            asyncio.run(service.mettre_a_jour_preferences_organisme(org_id, modeles))

        assert mongo_access.preference_collection.find_one({"organism_id": org_id}) is None

    def test_modele_deja_autorise_puis_desactive_reste_accepte(self, mongo_access, id_organisme_de_test, modeles):
        org_id = str(id_organisme_de_test)
        mongo_access.preference_collection.delete_one({"organism_id": org_id})
        try:
            asyncio.run(service.mettre_a_jour_preferences_organisme(org_id, modeles))

            _desactiver(mongo_access, modeles[1])
            resultat = asyncio.run(service.mettre_a_jour_preferences_organisme(org_id, modeles))

            assert resultat["allowed_models"] == modeles
        finally:
            mongo_access.preference_collection.delete_one({"organism_id": org_id})
