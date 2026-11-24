"""PreferenceMiddleware : l'organisme du compte l'emporte sur l'en-tête X-Organism-ID du client."""

from types import SimpleNamespace

import pytest
from app.api.middleware.preference_middleware import PreferenceMiddleware

MON_ORG = "6a6a0b712f418c2ee419925d"  # pragma: allowlist secret
AUTRE_ORG = "6a6a0b712f418c2ee419925e"  # pragma: allowlist secret


def _requete(en_tete=None):
    return SimpleNamespace(
        headers={"X-Organism-ID": en_tete} if en_tete else {},
        query_params={},
        url=SimpleNamespace(path="/api/prompts/create_prompt"),
    )


@pytest.fixture
def middleware(monkeypatch):
    instance = PreferenceMiddleware.__new__(PreferenceMiddleware)
    instance._extraire_email_utilisateur_du_jwt = lambda request: "u@test.fr"
    return instance


def _compte(monkeypatch, organisme):
    class FauxCRUD:
        def obtenir_utilisateur_par_email(self, email):
            return {"email": email, "organism_id": organisme}

    monkeypatch.setattr("app.api.middleware.preference_middleware.UserCRUD", FauxCRUD)


def test_en_tete_d_un_autre_organisme_ignore(middleware, monkeypatch):
    _compte(monkeypatch, MON_ORG)
    assert middleware._extraire_id_organisme(_requete(en_tete=AUTRE_ORG)) == MON_ORG


def test_compte_sans_organisme_garde_l_en_tete(middleware, monkeypatch):
    _compte(monkeypatch, None)
    assert middleware._extraire_id_organisme(_requete(en_tete=AUTRE_ORG)) == AUTRE_ORG
