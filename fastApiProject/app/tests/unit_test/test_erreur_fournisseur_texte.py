"""Une erreur renvoyée par le fournisseur (HTTP 200 avec une clé « error ») ne produit ni historique ni réponse vide."""

import asyncio
from types import SimpleNamespace

import pytest
from app.core.exceptions import ExternalServiceException
from app.services.prompt_service import PromptService

REPONSE_OK = {"generated_response": "Bonjour", "cost": 0.001, "cost_found": True}
REPONSE_ERREUR = {
    "generated_response": "",
    "cost": 0.0,
    "cost_found": False,
    "error": "quota dépassé",
}


class FauxClientEden:
    def __init__(self, reponses):
        self.reponses = list(reponses)

    async def appeler_modele_via_fabrique(self, instance, prompt):
        return self.reponses.pop(0)


class FauxRegistre:
    def __init__(self):
        self.appels = []

    def enregistrer_appel(self, **kwargs):
        self.appels.append(kwargs)


class FausseBase:
    def __init__(self):
        self.insertions = []

    def insert_one(self, document):
        self.insertions.append(document)
        return SimpleNamespace(inserted_id=document["_id"])


def _service(reponses):
    service = object.__new__(PromptService)
    service.eden_client = FauxClientEden(reponses)
    service.consommation = FauxRegistre()
    service.crud = SimpleNamespace(db=FausseBase())
    service._encoding = SimpleNamespace(encode=lambda texte: texte.split())
    return service


MODELE_1 = SimpleNamespace(model="gpt-4o-mini")
MODELE_2 = SimpleNamespace(model="mistral-small")


def _creer_prompt(service):
    return asyncio.run(
        service.creer_prompt(MODELE_1, "Salut", "a@test.fr", "conversation")
    )


def _creer_comparaison(service):
    return asyncio.run(
        service.creer_comparaison(
            MODELE_1, MODELE_2, "Salut", "a@test.fr", "conversation"
        )
    )


def test_prompt_en_erreur_leve_une_erreur_et_n_enregistre_rien():
    service = _service([REPONSE_ERREUR])
    with pytest.raises(ExternalServiceException) as info:
        _creer_prompt(service)
    assert info.value.status_code == 503
    assert "quota dépassé" in info.value.log_details
    assert service.crud.db.insertions == []


def test_prompt_en_erreur_mais_facture_est_inscrit_au_registre():
    reponse = {**REPONSE_ERREUR, "cost": 0.002, "cost_found": True}
    service = _service([reponse])
    with pytest.raises(ExternalServiceException):
        _creer_prompt(service)
    assert len(service.consommation.appels) == 1
    assert service.crud.db.insertions == []


def test_prompt_normal_est_enregistre():
    service = _service([REPONSE_OK])
    document = _creer_prompt(service)
    assert document["generated_response"] == "Bonjour"
    assert len(service.crud.db.insertions) == 1


def test_comparaison_dont_un_modele_est_en_erreur_echoue_sans_historique():
    service = _service([REPONSE_OK, REPONSE_ERREUR])
    with pytest.raises(ExternalServiceException) as info:
        _creer_comparaison(service)
    assert "mistral-small" in info.value.log_details
    assert service.crud.db.insertions == []
    # le modèle qui a répondu a été facturé : il reste inscrit au registre
    modeles_factures = []
    for appel in service.consommation.appels:
        if appel["resultat_fournisseur"] is REPONSE_OK:
            modeles_factures.append(appel["modelused"])
    assert modeles_factures == ["gpt-4o-mini"]


def test_comparaison_normale_est_enregistree():
    service = _service([REPONSE_OK, REPONSE_OK])
    _creer_comparaison(service)
    assert len(service.crud.db.insertions) == 1
