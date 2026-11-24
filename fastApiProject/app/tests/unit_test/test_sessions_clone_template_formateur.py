"""Clonage de template : un Formateur ne crée une session que pour lui-même."""

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from app.models.session_template_model import CloneSessionTemplateRequest
from app.services.session_template_service import SessionTemplateService
from bson import ObjectId
from fastapi import HTTPException

FORMATEUR_ID = str(ObjectId())
AUTRE_ID = str(ObjectId())


class SuiteAtteinte(Exception):
    """Levée par obtenir_template : prouve que le contrôle du formateur a été passé."""


def _service():
    svc = SessionTemplateService.__new__(SessionTemplateService)

    def obtenir_template(*_args, **_kwargs):
        raise SuiteAtteinte

    svc.obtenir_template = obtenir_template
    # groupe toujours visible : ce fichier ne teste que le choix du formateur
    svc.session_service = SimpleNamespace(
        groups_col=SimpleNamespace(find_one=lambda *_a, **_k: {"_id": 1}),
        sessions_col=SimpleNamespace(find=lambda *_a, **_k: iter(())),
        _analyser_id=lambda raw, _label: ObjectId(raw),
    )
    return svc


def _requete(formateur_id):
    return CloneSessionTemplateRequest(
        group_id=str(ObjectId()),
        formateur_id=formateur_id,
        start_time=datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc),
    )


def _utilisateur(roles):
    return SimpleNamespace(id=FORMATEUR_ID, email="f@test.fr", roles=roles, organism_id=str(ObjectId()))


def test_formateur_ne_peut_pas_cloner_pour_un_autre_formateur():
    with pytest.raises(HTTPException) as exc:
        _service().cloner_template_dans_session("t", _requete(AUTRE_ID), _utilisateur(["Formateur"]))
    assert exc.value.status_code == 403


def test_formateur_clone_pour_lui_meme():
    with pytest.raises(SuiteAtteinte):
        _service().cloner_template_dans_session("t", _requete(FORMATEUR_ID), _utilisateur(["Formateur"]))


@pytest.mark.parametrize("roles", [["Admin"], ["SuperAdmin"], ["Admin", "Formateur"]])
def test_admin_choisit_n_importe_quel_formateur(roles):
    with pytest.raises(SuiteAtteinte):
        _service().cloner_template_dans_session("t", _requete(AUTRE_ID), _utilisateur(roles))
