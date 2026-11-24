"""Droits sur les modèles : le formateur d'une session reçoit ses modèles sans être membre du groupe."""

from datetime import datetime, timedelta, timezone

from app.services.model_rights_resolver import resoudre_droits_modeles
from bson import ObjectId

MAINTENANT = datetime(2026, 10, 19, 12, 0, tzinfo=timezone.utc)
FORMATEUR = str(ObjectId())
AUTRE = str(ObjectId())
GROUPE = ObjectId()


class FausseCollection:
    def __init__(self, docs):
        self.docs = docs

    def find(self, *_args, **_kwargs):
        return list(self.docs)

    def find_one(self, requete, *_args, **_kwargs):
        return next((d for d in self.docs if d["_id"] == requete["_id"]), None)


def _base():
    session = {
        "session_name": "S",
        "start_time": MAINTENANT - timedelta(hours=1),
        "end_time": MAINTENANT + timedelta(hours=1),
        "group_id": str(GROUPE),
        "formateur_id": FORMATEUR,
        "model_allocation": ["m1", "m2"],
    }
    groupe = {"_id": GROUPE, "membres": []}
    return {"sessions_db": FausseCollection([session]), "group_db": FausseCollection([groupe])}


def test_formateur_de_la_session_non_membre_recoit_les_modeles():
    assert resoudre_droits_modeles(FORMATEUR, MAINTENANT, _base(), user_roles=["Formateur"]) == {"m1", "m2"}


def test_autre_utilisateur_non_membre_ne_recoit_rien():
    assert resoudre_droits_modeles(AUTRE, MAINTENANT, _base(), user_roles=["Formateur"]) == set()
