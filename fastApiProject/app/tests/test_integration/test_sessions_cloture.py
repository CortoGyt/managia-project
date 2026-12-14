"""
Test d'intégration : clôture d'une session (POST /sessions/mark_complete/{id}).

Bilan de couverture du 11/12/2026 : marquer_session_terminee n'était jamais exécutée. Elle passe par une
transaction MongoDB sans repli : la base de test tourne en Replica Set (conftest, et REQUIRE_TRANSACTIONS=1 en CI).

Périmètre attendu : SuperAdmin toutes les sessions, Admin celles de son organisme, Formateur les siennes ;
hors périmètre, 404 (on ne révèle pas l'existence de la session).
"""
from datetime import datetime, timedelta, timezone

import pytest
from app.tests.conftest import ID_ORG_TEST
from bson import ObjectId


@pytest.fixture
def id_formateur_de_test(mongo_access):
    return str(mongo_access.utilisateurs_collection.find_one({"email": "test.formateur@test.com"})["_id"])


@pytest.fixture
def nouvelle_session(fabrique_session_en_base, id_formateur_de_test):
    """Session « En cours » de l'organisme de test, animée par le formateur de test (modifiable par paramètres)."""
    def _creer(**surcharges):
        debut = datetime.now(timezone.utc) - timedelta(hours=1)
        donnees = {
            "start_time": debut,
            "end_time": debut + timedelta(hours=3),
            "formateur_id": id_formateur_de_test,
            "formateur_name": "Formateur Test",
            "organization_id": str(ID_ORG_TEST),
            "group_id": str(ObjectId()),
            "model_allocation": [],
            "status": "En cours",
            **surcharges,
        }
        return str(fabrique_session_en_base(**donnees)["_id"])
    return _creer


def _statut(mongo_access, session_id):
    return mongo_access.sessions_collection.find_one({"_id": ObjectId(session_id)})["status"]


def _cloturer(client, entetes, session_id):
    return client.post(f"/sessions/mark_complete/{session_id}", headers=entetes)


class TestClotureSession:
    def test_le_formateur_cloture_sa_session_et_le_refait_sans_erreur(
        self, client, formateur_headers, mongo_access, nouvelle_session
    ):
        session_id = nouvelle_session()

        reponse = _cloturer(client, formateur_headers, session_id)

        assert reponse.status_code == 200, reponse.text
        assert reponse.json()["status"] == "Terminé"
        assert _statut(mongo_access, session_id) == "Terminé"

        # Idempotence : une seconde clôture renvoie la même session
        deuxieme = _cloturer(client, formateur_headers, session_id)
        assert deuxieme.status_code == 200, deuxieme.text
        assert deuxieme.json()["status"] == "Terminé"

    def test_le_formateur_ne_cloture_pas_la_session_d_un_autre(
        self, client, formateur_headers, mongo_access, nouvelle_session
    ):
        session_id = nouvelle_session(formateur_id=str(ObjectId()))

        reponse = _cloturer(client, formateur_headers, session_id)

        assert reponse.status_code == 404, reponse.text
        assert _statut(mongo_access, session_id) == "En cours"

    def test_l_admin_cloture_dans_son_organisme_seulement(
        self, client, entetes_admin, mongo_access, nouvelle_session
    ):
        session_du_sien = nouvelle_session()
        session_d_ailleurs = nouvelle_session(organization_id=str(ObjectId()))

        assert _cloturer(client, entetes_admin, session_du_sien).status_code == 200
        assert _statut(mongo_access, session_du_sien) == "Terminé"

        reponse = _cloturer(client, entetes_admin, session_d_ailleurs)
        assert reponse.status_code == 404, reponse.text
        assert _statut(mongo_access, session_d_ailleurs) == "En cours"

    def test_le_superadmin_cloture_n_importe_quelle_session(
        self, client, entetes_superadmin, mongo_access, nouvelle_session
    ):
        session_id = nouvelle_session(organization_id=str(ObjectId()), formateur_id=str(ObjectId()))

        assert _cloturer(client, entetes_superadmin, session_id).status_code == 200
        assert _statut(mongo_access, session_id) == "Terminé"

    def test_le_forme_n_a_pas_le_droit_de_cloturer(self, client, entetes_forme, mongo_access, nouvelle_session):
        session_id = nouvelle_session()

        reponse = _cloturer(client, entetes_forme, session_id)

        assert reponse.status_code == 403, reponse.text
        assert _statut(mongo_access, session_id) == "En cours"

    def test_session_inconnue_ou_identifiant_invalide(self, client, entetes_superadmin):
        assert _cloturer(client, entetes_superadmin, str(ObjectId())).status_code == 404
        assert _cloturer(client, entetes_superadmin, "pas-un-id").status_code == 400
