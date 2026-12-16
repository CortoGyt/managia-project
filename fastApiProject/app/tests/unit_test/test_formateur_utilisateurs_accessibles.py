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
        voulu = filtre["$or"][0]["membres"]
        ids_sessions = filtre["$or"][1]["_id"]["$in"]
        trouves = []
        for groupe in self.groupes:
            if voulu in groupe["membres"] or groupe.get("_id") in ids_sessions:
                trouves.append(groupe)
        return trouves


class FausseCollectionSessions:
    def __init__(self, sessions):
        self.sessions = sessions

    def find(self, filtre, projection=None):
        trouvees = []
        for session in self.sessions:
            if session["formateur_id"] == filtre["formateur_id"]:
                trouvees.append(session)
        return trouvees


def _utilisateur(roles, organism_id=ORG_A):
    return {"_id": ObjectId(), "roles": roles, "organism_id": organism_id}


def _service(groupes, sessions=()):
    svc = UserService.__new__(UserService)
    collections = {"group_db": FausseCollectionGroupes(groupes), "sessions_db": FausseCollectionSessions(sessions)}
    svc.obtenir_collection = collections.__getitem__
    return svc


def _ids(utilisateurs):
    ids = set()
    for utilisateur in utilisateurs:
        ids.add(str(utilisateur["_id"]))
    return ids


@pytest.fixture
def formateur():
    return _utilisateur(["Formateur"])


def test_membres_de_tous_les_groupes_du_formateur(formateur):
    a1 = _utilisateur(["Formé"])
    a2 = _utilisateur(["Formé"])
    b1 = _utilisateur(["Formé"])
    autre = _utilisateur(["Formé"])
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
    forme = _utilisateur(["Formé"])
    resultat = _service([])._utilisateurs_du_formateur(formateur, [formateur, forme])
    assert _ids(resultat) == _ids([formateur])


def test_admin_et_superadmin_membres_exclus(formateur):
    admin, superadmin, forme = (
        _utilisateur(["Admin"]),
        _utilisateur(["SuperAdmin"], None),
        _utilisateur(["Formé"]),
    )
    f = str(formateur["_id"])
    groupes = [
        {"membres": [f, str(admin["_id"]), str(superadmin["_id"]), str(forme["_id"])]}
    ]
    resultat = _service(groupes)._utilisateurs_du_formateur(
        formateur, [formateur, admin, superadmin, forme]
    )
    assert _ids(resultat) == _ids([formateur, forme])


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
    forme = _utilisateur(["Formé"])
    groupes = [{"membres": [str(formateur["_id"]), str(forme["_id"])]}]
    resultat = _service(groupes)._utilisateurs_du_formateur(
        formateur, [formateur, forme]
    )
    assert _ids(resultat) == _ids([formateur])


def test_membres_du_groupe_d_une_session_du_formateur(formateur):
    forme, autre = _utilisateur(["Formé"]), _utilisateur(["Formé"])
    groupe_id = ObjectId()
    groupes = [
        {"_id": groupe_id, "membres": [str(forme["_id"])]},
        {"_id": ObjectId(), "membres": [str(autre["_id"])]},
    ]
    sessions = [{"formateur_id": str(formateur["_id"]), "group_id": str(groupe_id)}]
    resultat = _service(groupes, sessions)._utilisateurs_du_formateur(formateur, [formateur, forme, autre])
    assert _ids(resultat) == _ids([formateur, forme])
