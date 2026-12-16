"""Les comparaisons d'une page ne sont renvoyées qu'à leur auteur."""

import asyncio

from app.crud.prompt_crud import PromptCRUD
from app.services.prompt_service import PromptService


class FauxCurseur(list):
    def sort(self, *_args, **_kwargs):
        return self


class FausseCollection:
    def __init__(self, documents):
        self.documents = documents

    def find(self, filtre):
        trouves = FauxCurseur()
        for document in self.documents:
            correspond = True
            for cle, valeur in filtre.items():
                if document.get(cle) != valeur:
                    correspond = False
            if correspond:
                trouves.append(document)
        return trouves


def _ids(documents):
    ids = []
    for document in documents:
        ids.append(document["_id"])
    return ids


def _crud_avec(documents):
    crud = object.__new__(PromptCRUD)
    crud.db = FausseCollection(documents)
    return crud


DOCUMENTS = [
    {
        "_id": "1",
        "type": "comparison",
        "page": "conversation",
        "user_email": "alice@test.com",
    },
    {
        "_id": "2",
        "type": "comparison",
        "page": "conversation",
        "user_email": "bob@test.com",
    },
    {"_id": "3", "type": "comparison", "page": "autre", "user_email": "alice@test.com"},
    {
        "_id": "4",
        "type": "prompt",
        "page": "conversation",
        "user_email": "alice@test.com",
    },
]


def test_crud_ne_renvoie_que_les_comparaisons_de_l_utilisateur():
    resultat = _crud_avec(DOCUMENTS).obtenir_comparaisons_par_page(
        "alice@test.com", "conversation"
    )
    assert _ids(resultat) == ["1"]


def test_crud_utilisateur_sans_comparaison():
    assert (
        _crud_avec(DOCUMENTS).obtenir_comparaisons_par_page("carol@test.com", "conversation")
        == []
    )


def test_service_transmet_l_email_de_l_utilisateur():
    service = object.__new__(PromptService)
    service.crud = _crud_avec(DOCUMENTS)
    resultat = asyncio.run(
        service.lister_comparaisons_par_page("bob@test.com", "conversation")
    )
    assert _ids(resultat) == ["2"]
