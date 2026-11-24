"""
Test d'intégration : la mise à jour d'une session refuse une fin qui n'est
pas strictement après le début, que les deux dates soient envoyées ou une seule.

Avant le correctif, SessionUpdate ne contrôlait rien et mettre_a_jour_session n'utilisait pas la date restée en base :
la réponse SessionDisplay échouait en 500 après l'écriture. Désormais : 400 avant toute écriture.

La session est insérée directement en base (début 10 h, fin 12 h UTC) ; la mise à jour passe par la vraie route.
"""

from datetime import datetime, timezone

import pytest
from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST

DEBUT = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
FIN = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)


def _creer_session(fabrique_session_en_base, **champs):
    donnees = {
        "session_name": "Session dates",
        "start_time": DEBUT,
        "end_time": FIN,
        "formateur_id": "formateur-test",
        "organization_id": str(ID_ORG_TEST),
        "group_id": str(ID_GROUPE_TEST),
        "model_allocation": [],
        "status": "En cours",
    }
    donnees.update(champs)
    return fabrique_session_en_base(**donnees)


def _modifier(client, tokens_de_connexion, session, corps):
    return client.put(
        f"/sessions/update/{session['_id']}",
        json=corps,
        headers={"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"},
    )


def _en_utc(valeur):
    """Selon le client Mongo, les dates lues portent ou non un fuseau : on les ramène toujours en UTC."""
    return valeur.replace(tzinfo=timezone.utc) if valeur.tzinfo is None else valeur


def _dates_en_base(mongo_access, session):
    """Dates stockées, en UTC."""
    doc = mongo_access.sessions_collection.find_one({"_id": session["_id"]})
    return _en_utc(doc["start_time"]), _en_utc(doc["end_time"])


class TestDatesRefusees:
    @pytest.mark.parametrize(
        "corps",
        [
            pytest.param({"start_time": "2026-06-01T14:00:00Z"}, id="debut_apres_la_fin_stockee"),
            pytest.param({"start_time": "2026-06-01T16:00:00+02:00"}, id="debut_apres_la_fin_stockee_avec_decalage"),
            pytest.param({"start_time": "2026-06-01T12:00:00Z"}, id="debut_egal_a_la_fin_stockee"),
            pytest.param({"end_time": "2026-06-01T09:00:00Z"}, id="fin_avant_le_debut_stocke"),
            pytest.param({"end_time": "2026-06-01T10:00:00Z"}, id="fin_egale_au_debut_stocke"),
            pytest.param(
                {"start_time": "2026-06-01T15:00:00Z", "end_time": "2026-06-01T14:00:00Z"},
                id="deux_dates_incoherentes",
            ),
        ],
    )
    def test_dates_incoherentes_repondent_400_sans_rien_ecrire(
        self, client, tokens_de_connexion, fabrique_session_en_base, mongo_access, corps
    ):
        session = _creer_session(fabrique_session_en_base)

        reponse = _modifier(client, tokens_de_connexion, session, corps)

        assert reponse.status_code == 400, reponse.text
        debut, fin = _dates_en_base(mongo_access, session)
        assert debut == DEBUT
        assert fin == FIN


class TestDatesAcceptees:
    def test_une_seule_date_coherente_est_acceptee(self, client, tokens_de_connexion, fabrique_session_en_base, mongo_access):
        session = _creer_session(fabrique_session_en_base)

        reponse = _modifier(client, tokens_de_connexion, session, {"end_time": "2026-06-01T13:00:00Z"})

        assert reponse.status_code == 200, reponse.text
        debut, fin = _dates_en_base(mongo_access, session)
        assert debut == DEBUT
        assert fin == datetime(2026, 6, 1, 13, 0, tzinfo=timezone.utc)

    def test_deux_dates_coherentes_sont_acceptees(self, client, tokens_de_connexion, fabrique_session_en_base, mongo_access):
        session = _creer_session(fabrique_session_en_base)

        reponse = _modifier(
            client,
            tokens_de_connexion,
            session,
            {"start_time": "2026-06-02T08:00:00Z", "end_time": "2026-06-02T09:00:00Z"},
        )

        assert reponse.status_code == 200, reponse.text
        debut, fin = _dates_en_base(mongo_access, session)
        assert debut == datetime(2026, 6, 2, 8, 0, tzinfo=timezone.utc)
        assert fin == datetime(2026, 6, 2, 9, 0, tzinfo=timezone.utc)

    def test_la_description_seule_n_est_pas_controlee(self, client, tokens_de_connexion, fabrique_session_en_base):
        session = _creer_session(fabrique_session_en_base)

        reponse = _modifier(client, tokens_de_connexion, session, {"description": "Nouvelle description"})

        assert reponse.status_code == 200, reponse.text

    def test_une_session_sans_fin_en_base_accepte_une_nouvelle_date_de_debut(
        self, client, tokens_de_connexion, fabrique_session_en_base, mongo_access
    ):
        """Ancien document sans end_time : pas de comparaison possible, la mise à jour n'est pas bloquée."""
        session = _creer_session(fabrique_session_en_base)
        mongo_access.sessions_collection.update_one({"_id": session["_id"]}, {"$unset": {"end_time": ""}})

        reponse = _modifier(client, tokens_de_connexion, session, {"start_time": "2026-06-03T08:00:00Z"})

        assert reponse.status_code == 200, reponse.text
