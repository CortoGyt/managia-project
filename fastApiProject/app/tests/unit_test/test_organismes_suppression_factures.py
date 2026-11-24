"""Tests unitaires : la suppression d'un organisme est refusée s'il est référencé par des factures.

MongoDB ne vérifie pas les références : c'est le service qui garantit qu'aucune facture ne pointe
vers un organisme supprimé. Les trois CRUD sont remplacés par des faux, aucune base n'est utilisée.
"""

from unittest.mock import MagicMock

import pytest
from app.services.base import ServiceBase
from app.services.organisme_service import OrganismeService
from bson import ObjectId
from fastapi import HTTPException
from pymongo.errors import PyMongoError

ID_ORGANISME = str(ObjectId())


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr("app.services.organisme_service.OrganismeCRUD", lambda: MagicMock())
    monkeypatch.setattr("app.services.organisme_service.UserCRUD", lambda: MagicMock())
    monkeypatch.setattr("app.services.organisme_service.FactureCRUD", lambda: MagicMock())
    organisme_service = OrganismeService()
    organisme_service.crud.compter_dependances.return_value = {"utilisateurs": 0, "groupes": 0, "sessions": 0}
    return organisme_service


def references(service, brouillons=0, emises=0):
    service.facture_crud.compter_par_organisme.return_value = {"brouillons": brouillons, "emises": emises}


class TestSuppressionOrganismeAvecFactures:

    def test_sans_facture_la_suppression_est_deleguee_au_crud(self, service):
        references(service)
        service.crud.supprimer_organisme.return_value = MagicMock(deleted_count=1)

        resultat = service.supprimer_organisme(ID_ORGANISME)

        service.crud.supprimer_organisme.assert_called_once_with(ID_ORGANISME)
        assert resultat.deleted_count == 1

    def test_un_brouillon_refuse_la_suppression(self, service):
        references(service, brouillons=2)

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 409
        assert "2 brouillon(s)" in erreur.value.detail
        assert "Supprimez-les d'abord" in erreur.value.detail
        service.crud.supprimer_organisme.assert_not_called()

    def test_une_facture_emise_refuse_la_suppression(self, service):
        references(service, emises=1)

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 409
        assert "1 facture(s) émise(s)" in erreur.value.detail
        assert "conservées" in erreur.value.detail
        service.crud.supprimer_organisme.assert_not_called()

    def test_les_emises_priment_sur_les_brouillons_dans_le_message(self, service):
        references(service, brouillons=3, emises=2)

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 409
        assert "émise(s)" in erreur.value.detail
        assert "brouillon" not in erreur.value.detail
        service.crud.supprimer_organisme.assert_not_called()

    def test_l_identifiant_est_normalise_en_minuscules_pour_le_comptage(self, service):
        references(service)
        service.crud.supprimer_organisme.return_value = MagicMock(deleted_count=1)

        service.supprimer_organisme(ID_ORGANISME.upper())

        service.facture_crud.compter_par_organisme.assert_called_once_with(ID_ORGANISME)
        # La suppression, elle, reçoit l'identifiant tel qu'il a été fourni
        service.crud.supprimer_organisme.assert_called_once_with(ID_ORGANISME.upper())

    def test_une_erreur_de_comptage_n_entraine_jamais_de_suppression(self, service):
        service.facture_crud.compter_par_organisme.side_effect = PyMongoError("base indisponible")

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 500
        service.crud.supprimer_organisme.assert_not_called()

    def test_une_erreur_du_crud_reste_une_erreur_500(self, service):
        references(service)
        service.crud.supprimer_organisme.side_effect = PyMongoError("échec d'écriture")

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 500
