"""
Tests unitaires du résolveur de droits sur les modèles

Couverture des tests :
- Logique de chevauchement pure (aucun appel à la base)
- Résolution des droits avec une base simulée
- Cas limites : aucun chevauchement, chevauchement partiel, inclusion totale, sessions adjacentes, sessions instantanées
"""

from datetime import datetime
from unittest.mock import MagicMock, Mock

import pytest

# Import des fonctions du résolveur
from app.api.endpoints.sessions import grouper_modeles_par_type
from app.services.model_rights_resolver import (
    resoudre_droits_modeles,
    sessions_se_chevauchant_pure,
)
from bson import ObjectId

# Marque tous les tests comme des tests unitaires (aucune base requise)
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


class TestResolutionDesDroitsSurLesModeles:
    """Teste la résolution des droits avec une base simulée"""

    @pytest.fixture
    def faux_client_base(self):
        """Crée un client MongoDB simulé prenant en charge __getitem__"""
        return MagicMock()

    @pytest.fixture
    def faux_collection_groupes(self):
        """Crée une collection groups simulée"""
        col = Mock()
        return col

    @pytest.fixture
    def faux_collection_sessions(self):
        """Crée une collection sessions simulée"""
        col = Mock()
        return col

    def test_utilisateur_hors_du_groupe_donne_un_ensemble_vide(self, faux_client_base, faux_collection_sessions, faux_collection_groupes):
        """Utilisateur dans une session chevauchante mais pas dans le groupe => résout vers un ensemble vide"""
        user_id = "user1"
        group_id = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": ["model1", "model2"]
            }
        ]

        # Le groupe existe mais l'utilisateur n'en est pas membre
        group_doc = {
            "_id": group_id,
            "membres": ["user2", "user3"]  # user1 absent
        }

        faux_collection_sessions.find.return_value = all_sessions
        faux_collection_groupes.find_one.return_value = group_doc
        faux_client_base.__getitem__.side_effect = lambda x: faux_collection_sessions if x == "sessions_db" else faux_collection_groupes

        result = resoudre_droits_modeles(user_id, timestamp, faux_client_base)
        assert result == set()

    def test_allocation_vide_donne_un_ensemble_vide(self, faux_client_base, faux_collection_sessions, faux_collection_groupes):
        """Session chevauchante mais avec une liste model_allocation vide"""
        user_id = "user1"
        group_id = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": []  # Vide
            }
        ]

        group_doc = {"_id": group_id, "membres": ["user1"]}

        faux_collection_sessions.find.return_value = all_sessions
        faux_collection_groupes.find_one.return_value = group_doc
        faux_client_base.__getitem__.side_effect = lambda x: faux_collection_sessions if x == "sessions_db" else faux_collection_groupes

        result = resoudre_droits_modeles(user_id, timestamp, faux_client_base)
        assert result == set()

    def test_session_d_un_groupe_inexistant_ignoree(self, faux_client_base, faux_collection_sessions, faux_collection_groupes):
        """Une session référençant un groupe inexistant => cette session est ignorée"""
        user_id = "user1"
        group_id = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": ["model1"]
            }
        ]

        # Le groupe n'existe pas
        faux_collection_sessions.find.return_value = all_sessions
        faux_collection_groupes.find_one.return_value = None
        faux_client_base.__getitem__.side_effect = lambda x: faux_collection_sessions if x == "sessions_db" else faux_collection_groupes

        result = resoudre_droits_modeles(user_id, timestamp, faux_client_base)
        assert result == set()

    def test_allocation_a_none_donne_un_ensemble_vide(self, faux_client_base, faux_collection_sessions, faux_collection_groupes):
        """Session avec model_allocation=None (programmation défensive)"""
        user_id = "user1"
        group_id = ObjectId()
        timestamp = datetime(2026, 7, 15, 12, 0, 0)

        all_sessions = [
            {
                "_id": ObjectId(),
                "group_id": str(group_id),
                "start_time": datetime(2026, 7, 15, 10, 0, 0),
                "end_time": datetime(2026, 7, 15, 14, 0, 0),
                "model_allocation": None
            }
        ]

        group_doc = {"_id": group_id, "membres": ["user1"]}

        faux_collection_sessions.find.return_value = all_sessions
        faux_collection_groupes.find_one.return_value = group_doc
        faux_client_base.__getitem__.side_effect = lambda x: faux_collection_sessions if x == "sessions_db" else faux_collection_groupes

        result = resoudre_droits_modeles(user_id, timestamp, faux_client_base)
        assert result == set()


@pytest.mark.unit
class TestGroupementDesModelesParType:
    """Tests unitaires de la fonction pure grouper_modeles_par_type() (aucun appel à la base, aucune fixture)"""

    def test_groupement_de_modeles_de_types_differents(self):
        """Test du groupement avec des modèles de types différents."""
        enriched_models = [
            {"model_id": "gpt-4o-mini", "type": "text", "display_name": "GPT-4o Mini"},
            {"model_id": "mistral-small", "type": "text", "display_name": "Mistral Small"},
            {"model_id": "dall-e-3", "type": "image", "display_name": "DALL-E 3"},
            {"model_id": "amazon-nova-reel-1-0", "type": "video", "display_name": "Amazon Nova Reel 1.0"}
        ]

        result = grouper_modeles_par_type(enriched_models)

        assert "text" in result
        assert "image" in result
        assert "video" in result
        assert len(result["text"]) == 2
        assert len(result["image"]) == 1
        assert len(result["video"]) == 1
        assert result["text"][0]["model_id"] == "gpt-4o-mini"
        assert result["image"][0]["model_id"] == "dall-e-3"

    def test_entree_vide_renvoie_un_dictionnaire_vide(self):
        """Test qu'une entrée vide renvoie un dictionnaire vide."""
        result = grouper_modeles_par_type([])

        assert result == {}
        assert isinstance(result, dict)

    def test_types_sans_modele_omis(self):
        """Test que les types sans modèle sont omis du résultat."""
        enriched_models = [
            {"model_id": "gpt-4o-mini", "type": "text", "display_name": "GPT-4o Mini"},
            {"model_id": "dall-e-3", "type": "image", "display_name": "DALL-E 3"}
        ]

        result = grouper_modeles_par_type(enriched_models)

        # Le résultat devrait avoir text et image, mais PAS video
        assert "text" in result
        assert "image" in result
        assert "video" not in result
        assert len(result) == 2
