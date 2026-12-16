"""
Tests de ModelsConfigService, sans base de données : lecture de tous les modèles, activation et
désactivation d'un modèle, mise en forme pour l'API.

Le service est construit sans son __init__ (qui ouvrirait MongoDB) ; le CRUD des modèles et la recherche
des sessions qui utilisent un modèle sont remplacés par des doublures.
"""

from unittest.mock import MagicMock

import pytest
from app.core.exceptions import AppException, ValidationException
from app.services.models_config_service import ModelsConfigService

GPT = {
    "_id": "id1",
    "model_id": "gpt-4o-mini",
    "display_name": "GPT-4o Mini",
    "description": "Fast text model",
    "type": "text",
    "provider": "openai",
    "is_active": True,
    "endpoint": "https://api.openai.com",
}
DALLE = {
    "_id": "id2",
    "model_id": "dall-e-3",
    "display_name": "DALL-E 3",
    "description": "Image generation",
    "type": "image",
    "provider": "openai",
    "is_active": False,
    "endpoint": "https://api.openai.com",
}


def _mis_en_forme(modele):
    """Ce que _formater_modele renvoie pour un modèle complet, sans champs de désactivation."""
    return {
        "model_id": modele["model_id"],
        "display_name": modele["display_name"],
        "description": modele["description"],
        "type": modele["type"],
        "provider": modele["provider"],
        "is_active": modele["is_active"],
        "endpoint": modele["endpoint"],
        "disabled_reason": None,
        "disabled_by": None,
        "disabled_at": None,
    }


@pytest.fixture
def service():
    """Service sans base : faux CRUD, et aucune session n'utilise le modèle."""
    instance = ModelsConfigService.__new__(ModelsConfigService)
    instance.crud = MagicMock()
    instance._trouver_sessions_utilisant_modele = lambda model_id: []
    return instance


class TestLectureDeTousLesModeles:
    def test_lecture_reussie_de_tous_les_modeles(self, service):
        service.crud.lister_tous_les_modeles.return_value = [GPT, DALLE]

        assert service.obtenir_tous_les_modeles() == [_mis_en_forme(GPT), _mis_en_forme(DALLE)]

    def test_erreur_du_crud_a_la_lecture_geree(self, service):
        service.crud.lister_tous_les_modeles.side_effect = Exception("DB connection error")

        with pytest.raises(AppException) as erreur:
            service.obtenir_tous_les_modeles()

        assert erreur.value.message == "Échec de la récupération des modèles"


class TestActivationDUnModele:
    def test_activation_ou_desactivation_reussie(self, service):
        desactive = {**GPT, "is_active": False}
        service.crud.obtenir_modele_par_id.side_effect = [GPT, desactive]
        service.crud.mettre_a_jour_etat_actif_modele.return_value = True

        resultat = service.basculer_modele("gpt-4o-mini", False)

        assert resultat == _mis_en_forme(desactive)
        service.crud.mettre_a_jour_etat_actif_modele.assert_called_once()

    def test_activation_d_un_modele_inexistant(self, service):
        service.crud.obtenir_modele_par_id.return_value = None

        with pytest.raises(ValidationException) as erreur:
            service.basculer_modele("invalid-id", True)

        assert erreur.value.message == "Modèle 'invalid-id' introuvable"

    def test_echec_de_la_mise_a_jour_en_base(self, service):
        service.crud.obtenir_modele_par_id.return_value = GPT
        service.crud.mettre_a_jour_etat_actif_modele.return_value = False

        with pytest.raises(AppException) as erreur:
            service.basculer_modele("gpt-4o-mini", False)

        assert erreur.value.message == "Échec de la mise à jour de l’état du modèle dans la base de données"


class TestMiseEnFormeDUnModele:
    def test_mise_en_forme_avec_tous_les_champs(self, service):
        assert service._formater_modele(GPT) == _mis_en_forme(GPT)

    def test_mise_en_forme_sans_les_champs_optionnels(self, service):
        resultat = service._formater_modele({"model_id": "gpt-4o-mini", "type": "text", "is_active": True})

        assert resultat == {
            "model_id": "gpt-4o-mini",
            "display_name": "gpt-4o-mini",
            "description": "",
            "type": "text",
            "provider": "",
            "is_active": True,
            "endpoint": "",
            "disabled_reason": None,
            "disabled_by": None,
            "disabled_at": None,
        }
