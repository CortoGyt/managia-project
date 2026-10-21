"""PreferenceMiddleware : l'organisme du compte l'emporte sur l'en-tête X-Organism-ID du client."""

from types import SimpleNamespace

import pytest
from app.api.middleware.preference_middleware import PreferenceMiddleware
from app.crud import users_crud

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
    instance._extract_user_email_from_jwt = lambda request: "u@test.fr"
    return instance


def _compte(monkeypatch, organisme):
    class FauxCRUD:
        def get_user_by_email(self, email):
            return {"email": email, "organism_id": organisme}

    monkeypatch.setattr(users_crud, "UserCRUD", FauxCRUD)


def test_en_tete_d_un_autre_organisme_ignore(middleware, monkeypatch):
    _compte(monkeypatch, MON_ORG)
    assert middleware._extract_org_id(_requete(en_tete=AUTRE_ORG)) == MON_ORG


def test_compte_sans_organisme_garde_l_en_tete(middleware, monkeypatch):
    _compte(monkeypatch, None)
    assert middleware._extract_org_id(_requete(en_tete=AUTRE_ORG)) == AUTRE_ORG
