"""Clonage de template : un Formateur ne choisit qu'un groupe qu'il voit."""

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from app.models.session_template_model import CloneSessionTemplateRequest
from app.services.session_template_service import SessionTemplateService
from bson import ObjectId
from fastapi import HTTPException

FORMATEUR_ID = str(ObjectId())
GROUPE_ID = str(ObjectId())


class SuiteAtteinte(Exception):
    """Levée par obtenir_template : prouve que le contrôle du groupe a été passé."""


class FausseCollection:
    def __init__(self, resultat=None, docs=()):
        self.resultat = resultat
        self.docs = list(docs)
        self.requetes = []

    def find_one(self, requete, *_args, **_kwargs):
        self.requetes.append(requete)
        return self.resultat

    def find(self, *_args, **_kwargs):
        return iter(self.docs)


def _service(groupe_visible):
    svc = SessionTemplateService.__new__(SessionTemplateService)
    groups_col = FausseCollection({"_id": 1} if groupe_visible else None)
    svc.session_service = SimpleNamespace(
        groups_col=groups_col,
        sessions_col=FausseCollection(docs=[{"group_id": GROUPE_ID}]),
        _analyser_id=lambda raw, _label: ObjectId(raw),
    )

    def obtenir_template(*_args, **_kwargs):
        raise SuiteAtteinte

    svc.obtenir_template = obtenir_template
    return svc, groups_col


def _requete(group_id=GROUPE_ID):
    return CloneSessionTemplateRequest(
        group_id=group_id,
        formateur_id=FORMATEUR_ID,
        start_time=datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc),
    )


def _utilisateur(roles):
    return SimpleNamespace(id=FORMATEUR_ID, email="f@test.fr", roles=roles, organism_id=str(ObjectId()))


def test_formateur_groupe_non_visible_donne_404():
    svc, _ = _service(groupe_visible=False)
    with pytest.raises(HTTPException) as exc:
        svc.cloner_template_dans_session("t", _requete(), _utilisateur(["Formateur"]))
    assert exc.value.status_code == 404


def test_formateur_groupe_visible_passe_et_filtre_par_membre_ou_session():
    svc, groups_col = _service(groupe_visible=True)
    with pytest.raises(SuiteAtteinte):
        svc.cloner_template_dans_session("t", _requete(), _utilisateur(["Formateur"]))
    id_filtre, filtre_formateur = groups_col.requetes[0]["$and"]
    assert id_filtre == {"_id": ObjectId(GROUPE_ID)}
    assert filtre_formateur == {"$or": [{"membres": FORMATEUR_ID}, {"_id": {"$in": [ObjectId(GROUPE_ID)]}}]}


@pytest.mark.parametrize("roles", [["Admin"], ["SuperAdmin"], ["Admin", "Formateur"]])
def test_admin_n_est_pas_soumis_au_controle_de_groupe(roles):
    svc, groups_col = _service(groupe_visible=False)
    with pytest.raises(SuiteAtteinte):
        svc.cloner_template_dans_session("t", _requete(), _utilisateur(roles))
    assert groups_col.requetes == []
