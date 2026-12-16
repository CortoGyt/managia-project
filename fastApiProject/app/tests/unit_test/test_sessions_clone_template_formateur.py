"""Clonage de template par un Formateur : il ne crée une session que pour lui-même, dans un groupe qu'il voit.

Admin et SuperAdmin ne sont soumis à aucun de ces deux contrôles. Le service est construit sans base ;
obtenir_template lève SuiteAtteinte, ce qui prouve que les contrôles ont été passés.
"""

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from app.models.session_template_model import CloneSessionTemplateRequest
from app.services.session_template_service import SessionTemplateService
from bson import ObjectId
from fastapi import HTTPException

FORMATEUR_ID = str(ObjectId())
AUTRE_ID = str(ObjectId())
GROUPE_ID = str(ObjectId())
ROLES_ADMIN = [["Admin"], ["SuperAdmin"], ["Admin", "Formateur"]]


class SuiteAtteinte(Exception):
    """Levée par obtenir_template : prouve que les contrôles du formateur et du groupe ont été passés."""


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


def _service(groupe_visible=True):
    """Service sans base ; renvoie aussi la fausse collection des groupes pour lire les requêtes faites."""
    service = SessionTemplateService.__new__(SessionTemplateService)
    groupes = FausseCollection({"_id": 1} if groupe_visible else None)
    service.session_service = SimpleNamespace(
        groups_col=groupes,
        sessions_col=FausseCollection(docs=[{"group_id": GROUPE_ID}]),
        _analyser_id=lambda brut, _libelle: ObjectId(brut),
    )

    def obtenir_template(*_args, **_kwargs):
        raise SuiteAtteinte

    service.obtenir_template = obtenir_template
    return service, groupes


def _requete(formateur_id=FORMATEUR_ID):
    return CloneSessionTemplateRequest(
        group_id=GROUPE_ID,
        formateur_id=formateur_id,
        start_time=datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc),
    )


def _utilisateur(roles):
    return SimpleNamespace(id=FORMATEUR_ID, email="f@test.fr", roles=roles, organism_id=str(ObjectId()))


# ---------- choix du formateur ----------

def test_formateur_ne_peut_pas_cloner_pour_un_autre_formateur():
    service, _ = _service()
    with pytest.raises(HTTPException) as erreur:
        service.cloner_template_dans_session("t", _requete(AUTRE_ID), _utilisateur(["Formateur"]))
    assert erreur.value.status_code == 403
    assert erreur.value.detail == "Un Formateur ne peut créer une session que pour lui-même."


def test_formateur_clone_pour_lui_meme():
    service, _ = _service()
    with pytest.raises(SuiteAtteinte):
        service.cloner_template_dans_session("t", _requete(FORMATEUR_ID), _utilisateur(["Formateur"]))


@pytest.mark.parametrize("roles", ROLES_ADMIN)
def test_admin_choisit_n_importe_quel_formateur(roles):
    service, _ = _service()
    with pytest.raises(SuiteAtteinte):
        service.cloner_template_dans_session("t", _requete(AUTRE_ID), _utilisateur(roles))


# ---------- choix du groupe ----------

def test_formateur_groupe_non_visible_donne_404():
    service, _ = _service(groupe_visible=False)
    with pytest.raises(HTTPException) as erreur:
        service.cloner_template_dans_session("t", _requete(), _utilisateur(["Formateur"]))
    assert erreur.value.status_code == 404
    assert erreur.value.detail == "Groupe introuvable"


def test_formateur_groupe_visible_passe_et_filtre_par_membre_ou_session():
    service, groupes = _service(groupe_visible=True)
    with pytest.raises(SuiteAtteinte):
        service.cloner_template_dans_session("t", _requete(), _utilisateur(["Formateur"]))
    filtre_id, filtre_formateur = groupes.requetes[0]["$and"]
    assert filtre_id == {"_id": ObjectId(GROUPE_ID)}
    assert filtre_formateur == {"$or": [{"membres": FORMATEUR_ID}, {"_id": {"$in": [ObjectId(GROUPE_ID)]}}]}


@pytest.mark.parametrize("roles", ROLES_ADMIN)
def test_admin_n_est_pas_soumis_au_controle_de_groupe(roles):
    service, groupes = _service(groupe_visible=False)
    with pytest.raises(SuiteAtteinte):
        service.cloner_template_dans_session("t", _requete(), _utilisateur(roles))
    assert groupes.requetes == []
