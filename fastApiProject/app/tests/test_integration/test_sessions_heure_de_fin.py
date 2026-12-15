"""
Tests de validation de l'heure de fin d'une session à la création : end_time est obligatoire et doit être
strictement après start_time, sans durée minimale ni maximale.
"""

from datetime import datetime, timezone

import pytest
from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST


def _creer(client, tokens_de_connexion, mongo_access, nom, debut, fin=None):
    formateur = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
    payload = {
        "session_name": nom,
        "formateur_id": str(formateur["_id"]),
        "start_time": debut.isoformat(),
        "group_id": str(ID_GROUPE_TEST),
        "organization_id": str(ID_ORG_TEST),
    }
    if fin is not None:
        payload["end_time"] = fin.isoformat()
    headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}
    return client.post("/sessions/create_session", json=payload, headers=headers)


def _en_utc(valeur):
    date = datetime.fromisoformat(valeur.replace("Z", "+00:00"))
    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)
    return date


@pytest.mark.sessions
class TestValidationDeLHeureDeFin:

    @pytest.mark.parametrize(
        "debut, fin",
        [
            (datetime(2025, 2, 5, 10, 30, 45, tzinfo=timezone.utc), datetime(2025, 2, 5, 10, 30, 46, tzinfo=timezone.utc)),
            (datetime(2025, 2, 1, 9, 0, tzinfo=timezone.utc), datetime(2025, 2, 4, 17, 0, tzinfo=timezone.utc)),
        ],
        ids=["une_seconde", "plusieurs_jours"],
    )
    def test_creation_acceptee_quelle_que_soit_la_duree(
        self, client, tokens_de_connexion, mongo_access, suivi_documents, debut, fin
    ):
        response = _creer(client, tokens_de_connexion, mongo_access, "Durée acceptée", debut, fin)

        assert response.status_code == 201, response.text
        suivi_documents.suivre_document("sessions", response.json()["_id"])
        assert _en_utc(response.json()["end_time"]) == fin

    @pytest.mark.parametrize(
        "debut, fin",
        [
            (datetime(2025, 1, 21, 10, 0, tzinfo=timezone.utc), datetime(2025, 1, 21, 10, 0, tzinfo=timezone.utc)),
            (datetime(2025, 1, 22, 14, 0, tzinfo=timezone.utc), datetime(2025, 1, 22, 12, 0, tzinfo=timezone.utc)),
        ],
        ids=["fin_egale_au_debut", "fin_avant_le_debut"],
    )
    def test_creation_refusee_si_la_fin_n_est_pas_apres_le_debut(
        self, client, tokens_de_connexion, mongo_access, debut, fin
    ):
        response = _creer(client, tokens_de_connexion, mongo_access, "Durée refusée", debut, fin)

        assert response.status_code == 422, response.text
        corps = response.json()
        assert corps["error"] == "validation_error"
        assert len(corps["errors"]) == 1, corps
        assert "doit être strictement après start_time" in corps["errors"][0]["message"]

    def test_creation_refusee_sans_heure_de_fin(self, client, tokens_de_connexion, mongo_access):
        debut = datetime(2025, 1, 23, 9, 0, tzinfo=timezone.utc)

        response = _creer(client, tokens_de_connexion, mongo_access, "Sans heure de fin", debut)

        assert response.status_code == 422, response.text
        champs = []
        for erreur in response.json()["errors"]:
            champs.append(erreur["field"])
        assert champs == ["body → end_time"]
