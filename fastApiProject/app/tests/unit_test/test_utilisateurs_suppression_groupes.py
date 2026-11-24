"""Suppression d'un utilisateur : il est retiré des membres de ses groupes."""

from app.services.user_service import UserService
from bson import ObjectId


class FausseCollectionGroupes:
    def __init__(self, groupes):
        self.groupes = groupes

    def update_many(self, filtre, mise_a_jour):
        uid = filtre["membres"]
        a_retirer = mise_a_jour["$pull"]["membres"]
        assert uid == a_retirer
        modifies = 0
        for groupe in self.groupes:
            if uid in groupe["membres"]:
                groupe["membres"] = [m for m in groupe["membres"] if m != a_retirer]
                modifies += 1

        class Resultat:
            modified_count = modifies

        return Resultat()


class FausseCollectionEnPanne:
    def update_many(self, *_args, **_kwargs):
        raise RuntimeError("base indisponible")


class FauxCrud:
    def __init__(self, resultat):
        self.resultat = resultat
        self.appels = []

    def obtenir_utilisateur(self, user_id):
        return {"email": "utilisateur@exemple.fr"}

    def supprimer_utilisateur(self, user_id):
        self.appels.append(user_id)
        return self.resultat


def _service(groupes_col, resultat_suppression=True):
    svc = UserService.__new__(UserService)
    svc.crud = FauxCrud(resultat_suppression)
    svc.obtenir_collection = lambda nom: groupes_col
    return svc


def test_utilisateur_retire_de_tous_ses_groupes():
    cible, autre = str(ObjectId()), str(ObjectId())
    groupes = [
        {"membres": [cible, autre]},
        {"membres": [cible]},
        {"membres": [autre]},
    ]
    svc = _service(FausseCollectionGroupes(groupes))

    assert svc.supprimer_utilisateur(cible) is True

    assert groupes[0]["membres"] == [autre]
    assert groupes[1]["membres"] == []
    assert groupes[2]["membres"] == [autre]


def test_groupes_intacts_si_la_suppression_echoue():
    cible = str(ObjectId())
    groupes = [{"membres": [cible]}]
    svc = _service(FausseCollectionGroupes(groupes), resultat_suppression=False)

    assert svc.supprimer_utilisateur(cible) is False

    assert groupes[0]["membres"] == [cible]


def test_la_suppression_reussit_meme_si_le_nettoyage_des_groupes_echoue():
    svc = _service(FausseCollectionEnPanne())

    assert svc.supprimer_utilisateur(str(ObjectId())) is True
