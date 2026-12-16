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
        trouves = []
        for identifiant, document in self.documents.items():
            if identifiant in voulus:
                trouves.append(document)
        return trouves


@pytest.fixture
def service():
    svc = GroupService.__new__(GroupService)
    svc.users_col = FausseCollectionUtilisateurs()
    return svc


def _utilisateur(service, organism_id):
    return service.users_col.ajouter(organism_id)


@pytest.mark.parametrize(
    "utilisateur, organisme_du_groupe",
    [
        ({"organism_id": ObjectId(ORG_A)}, ORG_A),
        ({"organism_id": ORG_A}, ObjectId(ORG_A)),
    ],
    ids=["utilisateur_en_objectid", "groupe_en_objectid"],
)
def test_meme_organisme_compare_en_chaine(utilisateur, organisme_du_groupe):
    assert GroupService._meme_organisme(utilisateur, organisme_du_groupe)


@pytest.mark.parametrize(
    "utilisateur, organisme_du_groupe",
    [
        ({}, ORG_A),
        ({"organism_id": None}, ORG_A),
        ({"organism_id": ORG_A}, None),
        ({"organism_id": ORG_B}, ORG_A),
    ],
    ids=["champ_absent", "utilisateur_sans_organisme", "groupe_sans_organisme", "autre_organisme"],
)
def test_meme_organisme_refuse(utilisateur, organisme_du_groupe):
    assert not GroupService._meme_organisme(utilisateur, organisme_du_groupe)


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
    assert exc.value.detail == f"Utilisateur(s) introuvable(s) dans l'organisme du groupe : {etranger}"


def test_utilisateur_sans_organisme_refuse(service):
    sans_organisme = _utilisateur(service, None)
    with pytest.raises(HTTPException) as exc:
        service._valider_membres(ORG_A, [sans_organisme])
    assert exc.value.status_code == 404
    assert exc.value.detail == f"Utilisateur(s) introuvable(s) dans l'organisme du groupe : {sans_organisme}"


def test_utilisateur_inexistant_refuse(service):
    inconnu = str(ObjectId())
    with pytest.raises(HTTPException) as exc:
        service._valider_membres(ORG_A, [inconnu])
    assert exc.value.status_code == 404
    assert exc.value.detail == f"Utilisateur(s) introuvable(s) dans l'organisme du groupe : {inconnu}"


def test_les_refuses_sont_listes_dans_l_ordre_de_la_demande(service):
    membre = _utilisateur(service, ORG_A)
    etranger = _utilisateur(service, ORG_B)
    inconnu = str(ObjectId())
    with pytest.raises(HTTPException) as exc:
        service._valider_membres(ORG_A, [membre, etranger, inconnu])
    assert exc.value.status_code == 404
    assert exc.value.detail == f"Utilisateur(s) introuvable(s) dans l'organisme du groupe : {etranger}, {inconnu}"


def test_identifiant_invalide_refuse_en_400(service):
    with pytest.raises(HTTPException) as exc:
        service._valider_membres(ORG_A, ["pas-un-objectid"])
    assert exc.value.status_code == 400
    assert exc.value.detail == "Identifiant d'utilisateur invalide : pas-un-objectid"
