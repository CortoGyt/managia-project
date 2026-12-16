"""
Tests des erreurs de la fabrique de modèles (AIModelFactory), avec un dépôt de configuration simulé : un modèle
introuvable, un type non pris en charge et une configuration incomplète lèvent des erreurs applicatives (réponse JSON
propre, code HTTP adapté, message sans détail interne), et une configuration complète donne toujours une instance.
"""

import asyncio

import pytest
from app.factory.domain.exceptions import (
    ModelConfigurationError,
    ModelNotFoundError,
    UnsupportedModelTypeError,
)
from app.factory.domain.factory.ai_model_factory import AIModelFactory
from app.factory.domain.models.text import TextModel

CONFIG_COMPLETE = {
    "model_id": "gpt-4o-mini",
    "type": "text",
    "provider": "openai",
    "model_path": "gpt-4o-mini",
    "endpoint": "https://api.edenai.run/v2/text/generation/",
    "is_active": True,
}
MESSAGE_CONFIGURATION_INVALIDE = "Ce modèle est indisponible : configuration invalide"


class DepotSimule:
    """Dépôt de configuration qui renvoie toujours la même configuration (ou aucune)."""

    def __init__(self, config):
        self.config = config

    async def obtenir_par_id(self, model_id):
        if self.config is None:
            return None
        return dict(self.config)

    async def obtenir_par_chemin(self, model_path):
        return None


def _creer(config, model_id="gpt-4o-mini"):
    return asyncio.run(AIModelFactory(DepotSimule(config)).create(model_id))


def test_configuration_complete_donne_une_instance():
    instance = _creer(CONFIG_COMPLETE)

    assert isinstance(instance, TextModel)
    assert instance.endpoint == "https://api.edenai.run/v2/text/generation/"


def test_champ_endpoint_manquant_leve_une_erreur_applicative_503():
    config = dict(CONFIG_COMPLETE)
    del config["endpoint"]

    with pytest.raises(ModelConfigurationError) as erreur:
        _creer(config)

    assert erreur.value.status_code == 503
    assert erreur.value.message == MESSAGE_CONFIGURATION_INVALIDE
    assert erreur.value.log_details == "Configuration incomplète du modèle 'gpt-4o-mini' : champ manquant 'endpoint'."


def test_modele_introuvable_leve_une_erreur_applicative_404():
    with pytest.raises(ModelNotFoundError) as erreur:
        _creer(None, model_id="modele-inconnu")

    assert erreur.value.status_code == 404
    assert erreur.value.message == "Modèle introuvable ou désactivé"
    assert erreur.value.log_details == "Aucune configuration trouvée pour le modèle : modele-inconnu"


def test_type_non_pris_en_charge_leve_une_erreur_applicative_503():
    config = dict(CONFIG_COMPLETE)
    config["type"] = "audio"

    with pytest.raises(UnsupportedModelTypeError) as erreur:
        _creer(config)

    assert erreur.value.status_code == 503
    assert erreur.value.message == MESSAGE_CONFIGURATION_INVALIDE
    assert erreur.value.log_details == "Le type de modèle 'audio' n'est pas supporté par la Factory."
