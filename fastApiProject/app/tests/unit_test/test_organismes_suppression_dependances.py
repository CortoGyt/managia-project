"""Tests unitaires : la suppression d'un organisme est refusée s'il contient encore des utilisateurs,
des groupes ou des sessions.

Sans ce contrôle, ces documents resteraient en base avec un organism_id orphelin (impossible à gérer
depuis l'application). Les CRUD sont remplacés par des faux, aucune base n'est utilisée.
"""

from unittest.mock import MagicMock

import pytest
from app.services.base import ServiceBase
from app.services.organisme_service import OrganismeService
from bson import ObjectId
from fastapi import HTTPException

ID_ORGANISME = str(ObjectId())


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr("app.services.organisme_service.OrganismeCRUD", lambda: MagicMock())
    monkeypatch.setattr("app.services.organisme_service.UserCRUD", lambda: MagicMock())
    monkeypatch.setattr("app.services.organisme_service.FactureCRUD", lambda: MagicMock())
    organisme_service = OrganismeService()
    organisme_service.facture_crud.compter_par_organisme.return_value = {"brouillons": 0, "emises": 0}
    return organisme_service


def dependances(service, utilisateurs=0, groupes=0, sessions=0):
    service.crud.compter_dependances.return_value = {
        "utilisateurs": utilisateurs,
        "groupes": groupes,
        "sessions": sessions,
    }


class TestSuppressionOrganismeAvecDependances:

    def test_organisme_vide_est_supprime(self, service):
        dependances(service)
        service.crud.supprimer_organisme.return_value = MagicMock(deleted_count=1)

        resultat = service.supprimer_organisme(ID_ORGANISME)

        service.crud.supprimer_organisme.assert_called_once_with(ID_ORGANISME)
        assert resultat.deleted_count == 1

    def test_des_utilisateurs_refusent_la_suppression(self, service):
        dependances(service, utilisateurs=3)

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 409
        assert "3 utilisateur(s)" in erreur.value.detail
        assert "Supprimez-les d'abord" in erreur.value.detail
        service.crud.supprimer_organisme.assert_not_called()

    def test_des_groupes_refusent_la_suppression(self, service):
        dependances(service, groupes=2)

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 409
        assert "2 groupe(s)" in erreur.value.detail
        service.crud.supprimer_organisme.assert_not_called()

    def test_des_sessions_refusent_la_suppression(self, service):
        dependances(service, sessions=1)

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 409
        assert "1 session(s)" in erreur.value.detail
        service.crud.supprimer_organisme.assert_not_called()

    def test_le_message_liste_tout_ce_qui_reste(self, service):
        dependances(service, utilisateurs=2, groupes=1, sessions=4)

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert "2 utilisateur(s)" in erreur.value.detail
        assert "1 groupe(s)" in erreur.value.detail
        assert "4 session(s)" in erreur.value.detail
