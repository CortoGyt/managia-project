"""Création de groupe : un Admin ne crée que dans son propre organisme."""

import pytest
from app.models.users_model import UserDisplay
from app.services.group_service import GroupService
from bson import ObjectId
from fastapi import HTTPException

ORG_A = str(ObjectId())
ORG_B = str(ObjectId())


def _utilisateur(roles, organism_id):
    return UserDisplay.model_construct(
        id=str(ObjectId()), email="u@test.local", roles=roles, organism_id=organism_id
    )


@pytest.fixture
def service():
    # Le contrôle ne touche pas à la base : on évite l'initialisation de la connexion.
    return GroupService.__new__(GroupService)


def test_admin_dans_son_organisme_accepte(service):
    service._verifier_organisme_de_creation(ORG_A, _utilisateur(["Admin"], ORG_A))


def test_admin_dans_un_autre_organisme_refuse(service):
    with pytest.raises(HTTPException) as exc:
        service._verifier_organisme_de_creation(ORG_B, _utilisateur(["Admin"], ORG_A))
    assert exc.value.status_code == 403
    assert exc.value.detail == "Vous ne pouvez créer un groupe que dans votre propre organisme"


def test_admin_sans_organisme_refuse(service):
    with pytest.raises(HTTPException) as exc:
        service._verifier_organisme_de_creation(ORG_A, _utilisateur(["Admin"], None))
    assert exc.value.status_code == 403
    assert exc.value.detail == "Vous ne pouvez créer un groupe que dans votre propre organisme"


@pytest.mark.parametrize("organisme_du_superadmin", [None, ORG_A], ids=["sans_organisme", "autre_organisme"])
def test_superadmin_dans_nimporte_quel_organisme_accepte(service, organisme_du_superadmin):
    service._verifier_organisme_de_creation(ORG_B, _utilisateur(["SuperAdmin"], organisme_du_superadmin))


def test_appel_interne_sans_utilisateur_accepte(service):
    service._verifier_organisme_de_creation(ORG_B, None)


def test_organisme_compare_en_chaine(service):
    # L'organisme de l'utilisateur peut arriver en ObjectId.
    service._verifier_organisme_de_creation(
        ORG_A, _utilisateur(["Admin"], ObjectId(ORG_A))
    )
