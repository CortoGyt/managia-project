"""
Tests du refus des modèles désactivés dans les préférences d'un organisme.
La config est simulée : le fichier réel ne contient aucun modèle inactif.
"""

import asyncio
import importlib

import pytest

module = importlib.import_module("fastApiProject.app.services.preferences_service")
service = module.preferences_service


def _config(b_actif: bool) -> dict:
    return {
        "models": [
            {"model_id": "modele-a", "is_active": True},
            {"model_id": "modele-b", "is_active": b_actif},
        ]
    }


@pytest.mark.preferences
class TestPreferencesModelesDesactives:
    """Un modèle désactivé ne peut pas être ajouté aux préférences, mais un modèle déjà autorisé reste accepté."""

    def test_ajout_d_un_modele_desactive_refuse(self, monkeypatch, mongo_access, test_org_id):
        org_id = str(test_org_id)
        mongo_access.preference_collection.delete_one({"organism_id": org_id})
        monkeypatch.setattr(module, "load_model_config", lambda: _config(b_actif=False))

        with pytest.raises(ValueError, match="désactivés"):
            asyncio.run(service.update_org_preferences(org_id, ["modele-a", "modele-b"]))

        assert mongo_access.preference_collection.find_one({"organism_id": org_id}) is None

    def test_modele_deja_autorise_puis_desactive_reste_accepte(self, monkeypatch, mongo_access, test_org_id):
        org_id = str(test_org_id)
        mongo_access.preference_collection.delete_one({"organism_id": org_id})
        try:
            monkeypatch.setattr(module, "load_model_config", lambda: _config(b_actif=True))
            asyncio.run(service.update_org_preferences(org_id, ["modele-a", "modele-b"]))

            monkeypatch.setattr(module, "load_model_config", lambda: _config(b_actif=False))
            resultat = asyncio.run(service.update_org_preferences(org_id, ["modele-a", "modele-b"]))

            assert resultat["allowed_models"] == ["modele-a", "modele-b"]
        finally:
            mongo_access.preference_collection.delete_one({"organism_id": org_id})
