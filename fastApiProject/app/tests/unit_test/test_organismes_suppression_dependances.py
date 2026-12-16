"""Tests unitaires : la suppression d'un organisme est refusée tant qu'il contient des utilisateurs,
des groupes ou des sessions, ou qu'il est référencé par des factures.

Sans ce contrôle, ces documents resteraient en base avec un organism_id orphelin (impossible à gérer
depuis l'application) : MongoDB ne vérifie pas les références, c'est le service qui le garantit.
Les CRUD sont remplacés par des faux, aucune base n'est utilisée.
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
    """Organisme sans dépendance ni facture : chaque test ajoute ce qui le bloque."""
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr("app.services.organisme_service.OrganismeCRUD", lambda: MagicMock())
    monkeypatch.setattr("app.services.organisme_service.UserCRUD", lambda: MagicMock())
    monkeypatch.setattr("app.services.organisme_service.FactureCRUD", lambda: MagicMock())
    organisme_service = OrganismeService()
    dependances(organisme_service)
    references(organisme_service)
    return organisme_service


def dependances(service, utilisateurs=0, groupes=0, sessions=0):
    service.crud.compter_dependances.return_value = {
        "utilisateurs": utilisateurs,
        "groupes": groupes,
        "sessions": sessions,
    }


def references(service, brouillons=0, emises=0):
    service.facture_crud.compter_par_organisme.return_value = {"brouillons": brouillons, "emises": emises}


class TestSuppressionOrganismeAvecDependances:

    def test_organisme_vide_est_supprime(self, service):
        service.crud.supprimer_organisme.return_value = MagicMock(deleted_count=1)

        resultat = service.supprimer_organisme(ID_ORGANISME)

        service.crud.supprimer_organisme.assert_called_once_with(ID_ORGANISME)
        assert resultat.deleted_count == 1

    @pytest.mark.parametrize(
        "compte, reste",
        [
            ({"utilisateurs": 3}, "3 utilisateur(s)"),
            ({"groupes": 2}, "2 groupe(s)"),
            ({"sessions": 1}, "1 session(s)"),
        ],
        ids=["utilisateurs", "groupes", "sessions"],
    )
    def test_une_dependance_refuse_la_suppression(self, service, compte, reste):
        dependances(service, **compte)

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 409
        assert erreur.value.detail == f"Suppression impossible : cet organisme contient encore {reste}. Supprimez-les d'abord."
        service.crud.supprimer_organisme.assert_not_called()

    def test_le_message_liste_tout_ce_qui_reste(self, service):
        dependances(service, utilisateurs=2, groupes=1, sessions=4)

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.detail == (
            "Suppression impossible : cet organisme contient encore 2 utilisateur(s), 1 groupe(s), 4 session(s). "
            "Supprimez-les d'abord."
        )


class TestSuppressionOrganismeAvecFactures:

    def test_les_emises_priment_sur_les_brouillons_dans_le_message(self, service):
        references(service, brouillons=3, emises=2)

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 409
        assert erreur.value.detail == (
            "Suppression impossible : cet organisme est référencé par 2 facture(s) émise(s), qui doivent être conservées."
        )
        service.crud.supprimer_organisme.assert_not_called()

    def test_l_identifiant_est_normalise_en_minuscules_pour_le_comptage(self, service):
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
        assert erreur.value.detail == "Erreur de base de données"
        service.crud.supprimer_organisme.assert_not_called()

    def test_une_erreur_du_crud_reste_une_erreur_500(self, service):
        service.crud.supprimer_organisme.side_effect = PyMongoError("échec d'écriture")

        with pytest.raises(HTTPException) as erreur:
            service.supprimer_organisme(ID_ORGANISME)

        assert erreur.value.status_code == 500
        assert erreur.value.detail == "Erreur de base de données"
