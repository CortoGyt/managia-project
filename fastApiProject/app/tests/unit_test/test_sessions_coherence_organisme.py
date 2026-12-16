"""Tests unitaires : cohérence d'organisme entre session, groupe et formateur.

Sans accès MongoDB : les collections sont remplacées par des mocks.
- creer_session refuse un groupe / un formateur d'un autre organisme (400)
- le clonage de template détermine l'organisme de la session (SuperAdmin : celui du groupe)
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from app.models.session_model import SessionCreate
from app.models.session_template_model import CloneSessionTemplateRequest
from app.services.session_service import SessionService
from app.services.session_template_service import SessionTemplateService
from bson import ObjectId
from fastapi import HTTPException

ORG_A = str(ObjectId())
ORG_B = str(ObjectId())


def _service(group_org, formateur_org):
    service = SessionService.__new__(SessionService)
    service.client = MagicMock()
    service.sessions_col = MagicMock()
    service.groups_col = MagicMock()
    service.users_col = MagicMock()
    service.sessions_col.find_one.return_value = None
    service.sessions_col.insert_one.return_value = SimpleNamespace(inserted_id=ObjectId())
    service.users_col.find_one.return_value = {
        "_id": ObjectId(), "roles": ["Formateur"], "prenom": "Fo", "nom": "Rmateur",
        "email": "f@test.fr", "organism_id": formateur_org,
    }
    service.groups_col.find_one.return_value = {"_id": ObjectId(), "organism_id": group_org}
    return service


def _payload(org=ORG_A):
    start = datetime.now(timezone.utc)
    return SessionCreate(
        session_name="S1",
        start_time=start,
        end_time=start + timedelta(hours=1),
        formateur_id=str(ObjectId()),
        group_id=str(ObjectId()),
        organization_id=org,
    )


def test_creation_refusee_si_le_groupe_est_d_un_autre_organisme():
    service = _service(group_org=ORG_B, formateur_org=ORG_A)
    with pytest.raises(HTTPException) as erreur:
        service.creer_session(_payload(ORG_A))
    assert erreur.value.status_code == 400
    assert erreur.value.detail == "Le groupe n'appartient pas à l'organisme de la session"
    service.sessions_col.insert_one.assert_not_called()


def test_creation_refusee_si_le_formateur_est_d_un_autre_organisme():
    service = _service(group_org=ORG_A, formateur_org=ORG_B)
    with pytest.raises(HTTPException) as erreur:
        service.creer_session(_payload(ORG_A))
    assert erreur.value.status_code == 400
    assert erreur.value.detail == "Le formateur n'appartient pas à l'organisme de la session"
    service.sessions_col.insert_one.assert_not_called()


def test_creation_refusee_si_le_formateur_n_a_pas_d_organisme():
    service = _service(group_org=ORG_A, formateur_org=None)
    with pytest.raises(HTTPException) as erreur:
        service.creer_session(_payload(ORG_A))
    assert erreur.value.status_code == 400
    assert erreur.value.detail == "Le formateur n'appartient pas à l'organisme de la session"
    service.sessions_col.insert_one.assert_not_called()


def test_creation_reussie_si_meme_organisme():
    service = _service(group_org=ORG_A, formateur_org=ORG_A)
    service.creer_session(_payload(ORG_A))
    service.sessions_col.insert_one.assert_called_once()


def _template_service(template_org):
    service_templates = SessionTemplateService.__new__(SessionTemplateService)
    service_templates.session_service = MagicMock()
    service_templates.session_service.groups_col.find_one.return_value = {"_id": ObjectId(), "organism_id": ORG_B}
    service_templates.session_service._analyser_id.side_effect = lambda raw, label="ID": ObjectId(raw)
    service_templates.obtenir_template = MagicMock(return_value=SimpleNamespace(
        id=ObjectId(), name="T", description=None, default_duration=60,
        model_allocation=[], organization_id=template_org,
    ))
    return service_templates


def _clone_request():
    return CloneSessionTemplateRequest(
        group_id=str(ObjectId()),
        formateur_id=str(ObjectId()),
        start_time=datetime.now(timezone.utc),
    )


def test_clonage_du_superadmin_utilise_l_organisme_du_groupe():
    """SuperAdmin rattaché à l'organisme A qui clone dans un groupe de B : la session est dans B."""
    service_templates = _template_service(template_org=None)
    utilisateur = SimpleNamespace(roles=["SuperAdmin"], organism_id=ORG_A, email="sa@test.fr", id=ObjectId())
    service_templates.cloner_template_dans_session("tpl", _clone_request(), utilisateur)
    creee = service_templates.session_service.creer_session.call_args.args[0]
    assert creee.organization_id == ORG_B


def test_clonage_du_superadmin_sans_organisme_reussit():
    service_templates = _template_service(template_org=None)
    utilisateur = SimpleNamespace(roles=["SuperAdmin"], organism_id=None, email="sa@test.fr", id=ObjectId())
    service_templates.cloner_template_dans_session("tpl", _clone_request(), utilisateur)
    creee = service_templates.session_service.creer_session.call_args.args[0]
    assert creee.organization_id == ORG_B


def test_clonage_refuse_pour_un_template_prive_d_un_autre_organisme():
    service_templates = _template_service(template_org=ORG_A)  # template privé de A, groupe de B
    utilisateur = SimpleNamespace(roles=["SuperAdmin"], organism_id=None, email="sa@test.fr", id=ObjectId())
    with pytest.raises(HTTPException) as erreur:
        service_templates.cloner_template_dans_session("tpl", _clone_request(), utilisateur)
    assert erreur.value.status_code == 400
    assert erreur.value.detail == "Ce template appartient à un autre organisme que celui de la session"
    service_templates.session_service.creer_session.assert_not_called()


def test_clonage_de_l_admin_utilise_son_organisme():
    service_templates = _template_service(template_org=None)
    utilisateur = SimpleNamespace(roles=["Admin"], organism_id=ORG_A, email="ad@test.fr", id=ObjectId())
    service_templates.cloner_template_dans_session("tpl", _clone_request(), utilisateur)
    creee = service_templates.session_service.creer_session.call_args.args[0]
    assert creee.organization_id == ORG_A
