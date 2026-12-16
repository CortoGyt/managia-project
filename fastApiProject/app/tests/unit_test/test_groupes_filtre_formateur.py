"""Groupes d'un Formateur : membre OU groupe d'une de ses sessions."""

from app.utils.groupes_utils import filtre_groupes_du_formateur
from bson import ObjectId

FORMATEUR = str(ObjectId())


class FausseCollectionSessions:
    def __init__(self, sessions):
        self.sessions = sessions

    def find(self, filtre, projection=None):
        trouvees = []
        for session in self.sessions:
            if session["formateur_id"] == filtre["formateur_id"]:
                trouvees.append(session)
        return trouvees


def test_membre_ou_groupe_de_ses_sessions():
    g1, g2 = ObjectId(), ObjectId()
    sessions = [
        {"formateur_id": FORMATEUR, "group_id": str(g1)},
        {"formateur_id": FORMATEUR, "group_id": str(g2)},
        {"formateur_id": str(ObjectId()), "group_id": str(ObjectId())},
    ]
    filtre = filtre_groupes_du_formateur(FausseCollectionSessions(sessions), FORMATEUR)
    assert filtre == {"$or": [{"membres": FORMATEUR}, {"_id": {"$in": [g1, g2]}}]}


def test_sans_session_reste_membre_uniquement():
    filtre = filtre_groupes_du_formateur(FausseCollectionSessions([]), FORMATEUR)
    assert filtre == {"$or": [{"membres": FORMATEUR}, {"_id": {"$in": []}}]}


def test_identifiant_de_groupe_invalide_ignore():
    sessions = [
        {"formateur_id": FORMATEUR, "group_id": "pas-un-objectid"},
        {"formateur_id": FORMATEUR},
    ]
    filtre = filtre_groupes_du_formateur(FausseCollectionSessions(sessions), FORMATEUR)
    assert filtre["$or"][1] == {"_id": {"$in": []}}
