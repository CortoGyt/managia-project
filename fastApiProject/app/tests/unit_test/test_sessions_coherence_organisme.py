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
    svc = SessionService.__new__(SessionService)
    svc.client = MagicMock()
    svc.sessions_col = MagicMock()
    svc.groups_col = MagicMock()
    svc.users_col = MagicMock()
    svc.sessions_col.find_one.return_value = None
    svc.sessions_col.insert_one.return_value = SimpleNamespace(inserted_id=ObjectId())
    svc.users_col.find_one.return_value = {
        "_id": ObjectId(), "roles": ["Formateur"], "prenom": "Fo", "nom": "Rmateur",
        "email": "f@test.fr", "organism_id": formateur_org,
    }
    svc.groups_col.find_one.return_value = {"_id": ObjectId(), "organism_id": group_org}
    return svc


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
    svc = _service(group_org=ORG_B, formateur_org=ORG_A)
    with pytest.raises(HTTPException) as exc:
        svc.creer_session(_payload(ORG_A))
    assert exc.value.status_code == 400
    assert "groupe" in exc.value.detail.lower()
    svc.sessions_col.insert_one.assert_not_called()


def test_creation_refusee_si_le_formateur_est_d_un_autre_organisme():
    svc = _service(group_org=ORG_A, formateur_org=ORG_B)
    with pytest.raises(HTTPException) as exc:
        svc.creer_session(_payload(ORG_A))
    assert exc.value.status_code == 400
    assert "formateur" in exc.value.detail.lower()
    svc.sessions_col.insert_one.assert_not_called()


def test_creation_refusee_si_le_formateur_n_a_pas_d_organisme():
    svc = _service(group_org=ORG_A, formateur_org=None)
    with pytest.raises(HTTPException) as exc:
        svc.creer_session(_payload(ORG_A))
    assert exc.value.status_code == 400
    svc.sessions_col.insert_one.assert_not_called()


def test_creation_reussie_si_meme_organisme():
    svc = _service(group_org=ORG_A, formateur_org=ORG_A)
    svc.creer_session(_payload(ORG_A))
    svc.sessions_col.insert_one.assert_called_once()


def _template_service(template_org):
    tsvc = SessionTemplateService.__new__(SessionTemplateService)
    tsvc.session_service = MagicMock()
    tsvc.session_service.groups_col.find_one.return_value = {"_id": ObjectId(), "organism_id": ORG_B}
    tsvc.session_service._analyser_id.side_effect = lambda raw, label="ID": ObjectId(raw)
    tsvc.obtenir_template = MagicMock(return_value=SimpleNamespace(
        id=ObjectId(), name="T", description=None, default_duration=60,
        model_allocation=[], organization_id=template_org,
    ))
    return tsvc


def _clone_request():
    return CloneSessionTemplateRequest(
        group_id=str(ObjectId()),
        formateur_id=str(ObjectId()),
        start_time=datetime.now(timezone.utc),
    )


def test_clonage_du_superadmin_utilise_l_organisme_du_groupe():
    """SuperAdmin rattaché à l'organisme A qui clone dans un groupe de B : la session est dans B."""
    tsvc = _template_service(template_org=None)
    user = SimpleNamespace(roles=["SuperAdmin"], organism_id=ORG_A, email="sa@test.fr", id=ObjectId())
    tsvc.cloner_template_dans_session("tpl", _clone_request(), user)
    created = tsvc.session_service.creer_session.call_args.args[0]
    assert created.organization_id == ORG_B


def test_clonage_du_superadmin_sans_organisme_reussit():
    tsvc = _template_service(template_org=None)
    user = SimpleNamespace(roles=["SuperAdmin"], organism_id=None, email="sa@test.fr", id=ObjectId())
    tsvc.cloner_template_dans_session("tpl", _clone_request(), user)
    created = tsvc.session_service.creer_session.call_args.args[0]
    assert created.organization_id == ORG_B


def test_clonage_refuse_pour_un_template_prive_d_un_autre_organisme():
    tsvc = _template_service(template_org=ORG_A)  # template privé de A, groupe de B
    user = SimpleNamespace(roles=["SuperAdmin"], organism_id=None, email="sa@test.fr", id=ObjectId())
    with pytest.raises(HTTPException) as exc:
        tsvc.cloner_template_dans_session("tpl", _clone_request(), user)
    assert exc.value.status_code == 400
    tsvc.session_service.creer_session.assert_not_called()


def test_clonage_de_l_admin_utilise_son_organisme():
    tsvc = _template_service(template_org=None)
    user = SimpleNamespace(roles=["Admin"], organism_id=ORG_A, email="ad@test.fr", id=ObjectId())
    tsvc.cloner_template_dans_session("tpl", _clone_request(), user)
    created = tsvc.session_service.creer_session.call_args.args[0]
    assert created.organization_id == ORG_A
