"""
Résolveur de droits sur les modèles et regroupement des modèles par type, sans base de données.

- Chevauchement pur : une session couvre un horodatage sur [début, fin).
- Résolution avec des collections simulées : appartenance au groupe, formateur de la session, allocations vides.
- grouper_modeles_par_type : regroupement des modèles par type pour l'affichage.
"""

from datetime import datetime, timedelta

import pytest
from app.api.endpoints.sessions import grouper_modeles_par_type
from app.services.model_rights_resolver import (
    resoudre_droits_modeles,
    sessions_se_chevauchant_pure,
)
from bson import ObjectId

# Ignore les avertissements de dépréciation levés par les bibliothèques
pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


class TestChevauchementDeSessionsFonctionPure:
    """Teste la logique de chevauchement pure (aucun appel à la base, aucune fixture requise)"""

    def test_aucun_chevauchement_si_sessions_avant_ou_apres(self):
        """Des sessions complètement avant ou après l'horodatage ne devraient pas chevaucher"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 11, 0, 0),
                "_id": "session1"
            },
            {
                "start_time": datetime(2026, 7, 15, 13, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session2"
            }
        ]

        overlapping = sessions_se_chevauchant_pure(timestamp, sessions)
        assert overlapping == []

    def test_une_session_contenant_l_horodatage_chevauche(self):
        """Une session contenant l'horodatage devrait chevaucher"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session1"
            }
        ]

        overlapping = sessions_se_chevauchant_pure(timestamp, sessions)
        assert len(overlapping) == 1
        assert overlapping[0]["_id"] == "session1"

    def test_horodatage_au_debut_de_la_session_est_inclus(self):
        """Horodatage exactement au début de la session (inclusif)"""
        timestamp = datetime(2026, 7, 15, 10, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session1"
            }
        ]

        overlapping = sessions_se_chevauchant_pure(timestamp, sessions)
        assert len(overlapping) == 1

    def test_horodatage_a_la_fin_de_la_session_est_exclu(self):
        """Horodatage exactement à la fin de la session ne devrait PAS chevaucher (intervalle fermé-ouvert : [start, end))"""
        timestamp = datetime(2026, 7, 15, 14, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session1"
            }
        ]

        overlapping = sessions_se_chevauchant_pure(timestamp, sessions)
        assert overlapping == []

    def test_sessions_adjacentes_seule_la_suivante_chevauche(self):
        """Deux sessions adjacentes (fin de A == début de B) ne devraient pas chevaucher à la jonction"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)  # Fin de la première session

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 12, 0, 0),
                "_id": "session1"
            },
            {
                "start_time": datetime(2026, 7, 15, 12, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session2"
            }
        ]

        overlapping = sessions_se_chevauchant_pure(timestamp, sessions)
        # L'horodatage 12:00 :
        # - N'EST PAS dans [10:00, 12:00) (la fin est exclue)
        # - EST dans [12:00, 14:00) (le début est inclus)
        assert len(overlapping) == 1
        assert overlapping[0]["_id"] == "session2"

    def test_session_de_duree_nulle_ne_chevauche_jamais(self):
        """Une session instantanée (start == end, cas limite) devrait être gérée correctement"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 12, 0, 0),
                "end_time": datetime(2026, 7, 15, 12, 0, 0),
                "_id": "session_instant"
            }
        ]

        # [12:00, 12:00) est un intervalle vide, rien ne peut chevaucher
        overlapping = sessions_se_chevauchant_pure(timestamp, sessions)
        assert overlapping == []

    def test_plusieurs_sessions_chevauchent_le_meme_horodatage(self):
        """Plusieurs sessions chevauchant au même horodatage"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 13, 0, 0),
                "_id": "session1"
            },
            {
                "start_time": datetime(2026, 7, 15, 11, 0, 0),
                "end_time": datetime(2026, 7, 15, 12, 30, 0),
                "_id": "session2"
            },
            {
                "start_time": datetime(2026, 7, 15, 12, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session3"
            }
        ]

        overlapping = sessions_se_chevauchant_pure(timestamp, sessions)
        assert len(overlapping) == 3
        session_ids = set()
        for s in overlapping:
            session_ids.add(s["_id"])
        assert session_ids == {"session1", "session2", "session3"}

    def test_sessions_sans_heure_de_debut_ou_de_fin_ignorees(self):
        """Les sessions sans start_time ou end_time devraient être ignorées"""
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        sessions = [
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "_id": "session_no_end"
                # end_time manquant
            },
            {
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session_no_start"
                # start_time manquant
            },
            {
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "_id": "session_complete"
            }
        ]

        overlapping = sessions_se_chevauchant_pure(timestamp, sessions)
        assert len(overlapping) == 1
        assert overlapping[0]["_id"] == "session_complete"


class FausseCollection:
    """Collection simulée : find renvoie tout, find_one cherche par _id."""

    def __init__(self, docs):
        self.docs = docs

    def find(self, *_args, **_kwargs):
        return list(self.docs)

    def find_one(self, requete, *_args, **_kwargs):
        for document in self.docs:
            if document["_id"] == requete["_id"]:
                return document
        return None


HORODATAGE = datetime(2026, 7, 15, 12, 0, 0)
GROUPE = ObjectId()
FORMATEUR = str(ObjectId())


def _base(membres, model_allocation, groupe_existe=True, formateur_id=None):
    """Une session en cours sur GROUPE (10 h - 14 h), avec le groupe s'il existe."""
    session = {
        "_id": ObjectId(),
        "group_id": str(GROUPE),
        "start_time": HORODATAGE - timedelta(hours=2),
        "end_time": HORODATAGE + timedelta(hours=2),
        "model_allocation": model_allocation,
    }
    if formateur_id is not None:
        session["formateur_id"] = formateur_id
    groupes = []
    if groupe_existe:
        groupes.append({"_id": GROUPE, "membres": membres})
    return {"sessions_db": FausseCollection([session]), "group_db": FausseCollection(groupes)}


class TestResolutionDesDroitsSurLesModeles:
    """resoudre_droits_modeles avec des collections simulées."""

    def test_utilisateur_hors_du_groupe_donne_un_ensemble_vide(self):
        base = _base(membres=["user2", "user3"], model_allocation=["model1", "model2"])
        assert resoudre_droits_modeles("user1", HORODATAGE, base) == set()

    def test_allocation_vide_donne_un_ensemble_vide(self):
        base = _base(membres=["user1"], model_allocation=[])
        assert resoudre_droits_modeles("user1", HORODATAGE, base) == set()

    def test_session_d_un_groupe_inexistant_ignoree(self):
        base = _base(membres=["user1"], model_allocation=["model1"], groupe_existe=False)
        assert resoudre_droits_modeles("user1", HORODATAGE, base) == set()

    def test_allocation_a_none_donne_un_ensemble_vide(self):
        base = _base(membres=["user1"], model_allocation=None)
        assert resoudre_droits_modeles("user1", HORODATAGE, base) == set()

    def test_formateur_de_la_session_non_membre_recoit_les_modeles(self):
        base = _base(membres=[], model_allocation=["m1", "m2"], formateur_id=FORMATEUR)
        assert resoudre_droits_modeles(FORMATEUR, HORODATAGE, base, user_roles=["Formateur"]) == {"m1", "m2"}

    def test_autre_utilisateur_non_membre_ne_recoit_rien(self):
        base = _base(membres=[], model_allocation=["m1", "m2"], formateur_id=FORMATEUR)
        assert resoudre_droits_modeles(str(ObjectId()), HORODATAGE, base, user_roles=["Formateur"]) == set()


@pytest.mark.unit
class TestGroupementDesModelesParType:
    """grouper_modeles_par_type(), fonction pure de l'endpoint des sessions."""

    def test_groupement_de_modeles_de_types_differents(self):
        gpt = {"model_id": "gpt-4o-mini", "type": "text", "display_name": "GPT-4o Mini"}
        mistral = {"model_id": "mistral-small", "type": "text", "display_name": "Mistral Small"}
        dalle = {"model_id": "dall-e-3", "type": "image", "display_name": "DALL-E 3"}
        nova = {"model_id": "amazon-nova-reel-1-0", "type": "video", "display_name": "Amazon Nova Reel 1.0"}
        assert grouper_modeles_par_type([gpt, mistral, dalle, nova]) == {
            "text": [gpt, mistral],
            "image": [dalle],
            "video": [nova],
        }

    def test_entree_vide_renvoie_un_dictionnaire_vide(self):
        assert grouper_modeles_par_type([]) == {}

    def test_types_sans_modele_omis(self):
        gpt = {"model_id": "gpt-4o-mini", "type": "text", "display_name": "GPT-4o Mini"}
        dalle = {"model_id": "dall-e-3", "type": "image", "display_name": "DALL-E 3"}
        assert grouper_modeles_par_type([gpt, dalle]) == {"text": [gpt], "image": [dalle]}
