"""Droit à l'effacement : la suppression d'un utilisateur efface ou pseudonymise ses données personnelles."""

from types import SimpleNamespace

from app.services.user_service import UserService

EMAIL = "utilisateur@exemple.fr"
ID = "6a6776f101ec59623cd7ff8c"


class FausseCollection:
    def __init__(self, en_panne=False):
        self.en_panne = en_panne
        self.suppressions = []
        self.mises_a_jour = []

    def delete_many(self, filtre):
        if self.en_panne:
            raise RuntimeError("base indisponible")
        self.suppressions.append(filtre)

    def update_many(self, filtre, mise_a_jour):
        self.mises_a_jour.append((filtre, mise_a_jour))


class FauxCrud:
    def obtenir_utilisateur(self, user_id):
        return {"email": EMAIL}

    def supprimer_utilisateur(self, user_id):
        return True


def _service(collections, registre):
    svc = UserService.__new__(UserService)
    svc.crud = FauxCrud()
    svc.obtenir_collection = lambda nom: collections.setdefault(nom, FausseCollection())
    svc.mongo = SimpleNamespace(consommation_collection=registre)
    return svc


def test_la_suppression_efface_les_donnees_et_pseudonymise_le_registre():
    collections, registre = {}, FausseCollection()

    assert _service(collections, registre).supprimer_utilisateur(ID) is True

    for nom in ("prompt_db", "image_db", "video_db", "commentaire_db"):
        assert collections[nom].suppressions == [{"user_email": EMAIL}]
    assert registre.mises_a_jour == [
        ({"user_email": EMAIL}, {"$set": {"user_email": f"supprime-{ID}@anonyme.invalid"}})
    ]
    assert collections["sessions_db"].mises_a_jour == [
        ({"formateur_id": ID}, {"$set": {"formateur_name": "Formateur supprimé"}})
    ]


def test_la_suppression_reussit_meme_si_l_effacement_des_donnees_echoue():
    collections = {"prompt_db": FausseCollection(en_panne=True)}

    assert _service(collections, FausseCollection()).supprimer_utilisateur(ID) is True
