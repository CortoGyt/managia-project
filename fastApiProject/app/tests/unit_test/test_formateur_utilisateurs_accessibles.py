"""Gestion des utilisateurs : un Formateur voit les membres de tous ses groupes, ou lui seul."""

import pytest
from app.services.user_service import UserService
from bson import ObjectId

ORG_A = str(ObjectId())
ORG_B = str(ObjectId())


class FausseCollectionGroupes:
    def __init__(self, groupes):
        self.groupes = groupes

    def find(self, filtre):
        voulu = filtre["membres"]
        return [g for g in self.groupes if voulu in g["membres"]]


def _utilisateur(roles, organism_id=ORG_A):
    return {"_id": ObjectId(), "roles": roles, "organism_id": organism_id}


def _service(groupes):
    svc = UserService.__new__(UserService)
    svc.get_collection = lambda nom: FausseCollectionGroupes(groupes)
    return svc


def _ids(utilisateurs):
    return {str(u["_id"]) for u in utilisateurs}


@pytest.fixture
def formateur():
    return _utilisateur(["Formateur"])


def test_membres_de_tous_les_groupes_du_formateur(formateur):
    a1, a2, b1, autre = (_utilisateur(["Formé"]) for _ in range(4))
    f = str(formateur["_id"])
    groupes = [
        {"membres": [f, str(a1["_id"])]},
        {"membres": [f, str(a2["_id"])]},
        {"membres": [str(b1["_id"])]},
    ]
    resultat = _service(groupes)._utilisateurs_du_formateur(
        formateur, [formateur, a1, a2, b1, autre]
    )
    assert _ids(resultat) == _ids([formateur, a1, a2])


def test_formateur_sans_groupe_se_voit_lui_meme(formateur):
    formé = _utilisateur(["Formé"])
    resultat = _service([])._utilisateurs_du_formateur(formateur, [formateur, formé])
    assert _ids(resultat) == _ids([formateur])


def test_admin_et_superadmin_membres_exclus(formateur):
    admin, superadmin, formé = (
        _utilisateur(["Admin"]),
        _utilisateur(["SuperAdmin"], None),
        _utilisateur(["Formé"]),
    )
    f = str(formateur["_id"])
    groupes = [
        {"membres": [f, str(admin["_id"]), str(superadmin["_id"]), str(formé["_id"])]}
    ]
    resultat = _service(groupes)._utilisateurs_du_formateur(
        formateur, [formateur, admin, superadmin, formé]
    )
    assert _ids(resultat) == _ids([formateur, formé])


def test_membre_d_un_autre_organisme_exclu(formateur):
    etranger, collegue = _utilisateur(["Formé"], ORG_B), _utilisateur(["Formé"])
    f = str(formateur["_id"])
    groupes = [{"membres": [f, str(etranger["_id"]), str(collegue["_id"])]}]
    resultat = _service(groupes)._utilisateurs_du_formateur(
        formateur, [formateur, etranger, collegue]
    )
    assert _ids(resultat) == _ids([formateur, collegue])


def test_formateur_sans_organisme_ne_voit_que_lui_meme():
    formateur = _utilisateur(["Formateur"], None)
    formé = _utilisateur(["Formé"])
    groupes = [{"membres": [str(formateur["_id"]), str(formé["_id"])]}]
    resultat = _service(groupes)._utilisateurs_du_formateur(
        formateur, [formateur, formé]
    )
    assert _ids(resultat) == _ids([formateur])
