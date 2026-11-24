"""
Test de la route POST /prompts/creer_prompt/{model_id} avec un modèle mal configuré : la réponse est une erreur JSON
lisible (503 pour une configuration incomplète, 404 pour un modèle introuvable) qui porte les en-têtes CORS, au lieu
d'un 500 brut que le navigateur présente à tort comme un problème de CORS. Le dépôt de configuration de la fabrique
est simulé, aucun appel à EdenAI n'a lieu.
"""

from app.api.endpoints import prompts as module_prompts

ORIGINE = "http://localhost:3000"
URL = "/prompts/create_prompt/gpt-4o-mini?page=test_configuration"


class DepotSimule:
    def __init__(self, config):
        self.config = config

    async def obtenir_par_id(self, model_id):
        if self.config is None:
            return None
        return dict(self.config)

    async def obtenir_par_chemin(self, model_path):
        return None


def _appeler(authenticated_client):
    return authenticated_client.post(URL, data={"user_prompt": "Bonjour"}, headers={"Origin": ORIGINE})


def test_configuration_incomplete_renvoie_un_503_json_avec_les_en_tetes_cors(authenticated_client, monkeypatch):
    config = {"model_id": "gpt-4o-mini", "type": "text", "provider": "openai", "model_path": "gpt-4o-mini"}
    monkeypatch.setattr(module_prompts.factory, "config_repo", DepotSimule(config))

    reponse = _appeler(authenticated_client)

    assert reponse.status_code == 503
    assert reponse.json()["error"] == "ModelConfigurationError"
    assert "endpoint" not in reponse.text
    assert reponse.headers.get("access-control-allow-origin") == ORIGINE


def test_modele_introuvable_renvoie_un_404_json_avec_les_en_tetes_cors(authenticated_client, monkeypatch):
    monkeypatch.setattr(module_prompts.factory, "config_repo", DepotSimule(None))

    reponse = _appeler(authenticated_client)

    assert reponse.status_code == 404
    assert reponse.json()["error"] == "ModelNotFoundError"
    assert reponse.headers.get("access-control-allow-origin") == ORIGINE
