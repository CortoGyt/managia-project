"""Membres d'un groupe : chacun doit exister et appartenir à l'organisme du groupe."""

import pytest
from app.services.group_service import GroupService
from bson import ObjectId
from fastapi import HTTPException

ORG_A = str(ObjectId())
ORG_B = str(ObjectId())


class FausseCollectionUtilisateurs:
    """Remplace users_db : ne gère que find({"_id": {"$in": [...]}}, projection)."""

    def __init__(self):
        self.documents = {}

    def ajouter(self, organism_id):
        identifiant = ObjectId()
        self.documents[identifiant] = {"_id": identifiant, "organism_id": organism_id}
        return str(identifiant)

    def find(self, filtre, projection=None):
        voulus = filtre["_id"]["$in"]
        return [doc for ident, doc in self.documents.items() if ident in voulus]


@pytest.fixture
def service():
    svc = GroupService.__new__(GroupService)
    svc.users_col = FausseCollectionUtilisateurs()
    return svc


def _utilisateur(service, organism_id):
    return service.users_col.ajouter(organism_id)


def test_meme_organisme_compare_en_chaine():
    assert GroupService._meme_organisme({"organism_id": ObjectId(ORG_A)}, ORG_A)
    assert GroupService._meme_organisme({"organism_id": ORG_A}, ObjectId(ORG_A))


def test_meme_organisme_refuse_organisme_absent():
    assert not GroupService._meme_organisme({}, ORG_A)
    assert not GroupService._meme_organisme({"organism_id": None}, ORG_A)
    assert not GroupService._meme_organisme({"organism_id": ORG_A}, None)
    assert not GroupService._meme_organisme({"organism_id": ORG_B}, ORG_A)


def test_membres_de_l_organisme_acceptes(service):
    u1, u2 = _utilisateur(service, ORG_A), _utilisateur(service, ORG_A)
    assert service._valider_membres(ORG_A, [u1, u2]) == [u1, u2]


def test_liste_vide_acceptee(service):
    assert service._valider_membres(ORG_A, []) == []


def test_doublons_retires_en_gardant_l_ordre(service):
    u1, u2 = _utilisateur(service, ORG_A), _utilisateur(service, ORG_A)
    assert service._valider_membres(ORG_A, [u2, u1, u2]) == [u2, u1]


def test_utilisateur_d_un_autre_organisme_refuse(service):
    u1 = _utilisateur(service, ORG_A)
    etranger = _utilisateur(service, ORG_B)
    with pytest.raises(HTTPException) as exc:
        service._valider_membres(ORG_A, [u1, etranger])
    assert exc.value.status_code == 404
    assert etranger in exc.value.detail
    assert u1 not in exc.value.detail


def test_utilisateur_sans_organisme_refuse(service):
    sans_organisme = _utilisateur(service, None)
    with pytest.raises(HTTPException) as exc:
        service._valider_membres(ORG_A, [sans_organisme])
    assert exc.value.status_code == 404


def test_utilisateur_inexistant_refuse(service):
    with pytest.raises(HTTPException) as exc:
        service._valider_membres(ORG_A, [str(ObjectId())])
    assert exc.value.status_code == 404


def test_identifiant_invalide_refuse_en_400(service):
    with pytest.raises(HTTPException) as exc:
        service._valider_membres(ORG_A, ["pas-un-objectid"])
    assert exc.value.status_code == 400
