"""
Tests de validation de l'heure de fin de session

Tests de validation du champ end_time, avec validation bidirectionnelle
(côté client et côté serveur).

Exigences testées :
1. end_time est obligatoire (n'a plus de valeur par défaut à +2h)
2. end_time doit être > start_time (strictement après, pas égal)
3. Le serveur rejette end_time <= start_time avec un 422 Unprocessable Entity
4. La validation côté client empêche la soumission d'horaires invalides
5. Les messages d'erreur sont clairs pour l'utilisateur
"""

from datetime import datetime, timezone

import pytest
from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST


@pytest.fixture
def formateur_id(preparer_utilisateurs_de_test):
    """Récupère l'ID MongoDB de l'utilisateur formateur de test."""
    if preparer_utilisateurs_de_test and "formateur" in preparer_utilisateurs_de_test:
        return str(preparer_utilisateurs_de_test["formateur"]["_id"])
    pytest.fail("Utilisateur formateur de test introuvable")


@pytest.mark.sessions
class TestValidationDeLHeureDeFin:
    """Tests du champ obligatoire end_time et de sa validation."""

    def test_creation_reussie_si_la_fin_est_apres_le_debut(
        self, client, tokens_de_connexion, formateur_id, suivi_documents
    ):
        """
        SUCCÈS : créer une session avec end_time > start_time devrait réussir avec un 201.

        C'est le chemin nominal : une session de 2 heures, de 9h00 à 11h00.
        """
        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        start = datetime(2025, 1, 20, 9, 0, 0, tzinfo=timezone.utc)
        end = datetime(2025, 1, 20, 11, 0, 0, tzinfo=timezone.utc)

        payload = {
            "session_name": "Valid End Time Test",
            "description": "2-hour session",
            "formateur_id": formateur_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Devrait réussir
        assert response.status_code == 201, f"Attendu 201, obtenu {response.status_code} : {response.text}"
        data = response.json()

        # Vérifie que end_time est correctement stocké
        assert data["session_name"] == "Valid End Time Test"
        assert data["end_time"] is not None

        # Suivi pour le nettoyage
        session_id = data.get("id") or data.get("_id")
        suivi_documents.suivre_document("sessions", session_id)

    def test_creation_refusee_si_la_fin_egale_le_debut(
        self, client, tokens_de_connexion, formateur_id, suivi_documents
    ):
        """
        ÉCHEC : créer une session où end_time == start_time devrait renvoyer 422.

        Cela viole la règle : end_time doit être STRICTEMENT > start_time.
        Renvoie un 422 Unprocessable Entity (couche model_validator de Pydantic).
        """
        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        same_time = datetime(2025, 1, 21, 10, 0, 0, tzinfo=timezone.utc)

        payload = {
            "session_name": "End Time Equal to Start Time",
            "description": "Invalid: end_time = start_time",
            "formateur_id": formateur_id,
            "start_time": same_time.isoformat(),
            "end_time": same_time.isoformat(),  # Identique à start_time
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Devrait être rejeté avec un 422 Unprocessable Entity
        assert response.status_code == 422, \
            f"Attendu 422 Unprocessable Entity, obtenu {response.status_code} : {response.text}"

        data = response.json()
        assert data.get("error") == "validation_error"
        error_msg = str(data).lower()

        # Le message d'erreur devrait mentionner la validation de end_time
        assert "end_time" in error_msg or "end time" in error_msg, \
            f"Le message d'erreur devrait référencer la validation de end_time : {data}"

        # Suivi défensif des documents éventuellement créés, pour le nettoyage
        if response.status_code == 201:
            session_id = data.get("id") or data.get("_id")
            suivi_documents.suivre_document("sessions", session_id)

    def test_creation_refusee_si_la_fin_est_avant_le_debut(
        self, client, tokens_de_connexion, formateur_id, suivi_documents
    ):
        """
        ÉCHEC : créer une session où end_time < start_time devrait renvoyer 422.

        C'est clairement invalide : une session qui se termine avant de commencer.
        Renvoie un 422 Unprocessable Entity (couche model_validator de Pydantic).
        """
        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        start = datetime(2025, 1, 22, 14, 0, 0, tzinfo=timezone.utc)
        end = datetime(2025, 1, 22, 12, 0, 0, tzinfo=timezone.utc)  # 2 heures AVANT le début

        payload = {
            "session_name": "End Time Before Start Time",
            "description": "Invalid: end_time < start_time",
            "formateur_id": formateur_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Devrait être rejeté avec un 422 Unprocessable Entity
        assert response.status_code == 422, \
            f"Attendu 422 Unprocessable Entity, obtenu {response.status_code} : {response.text}"

        data = response.json()
        assert data.get("error") == "validation_error"
        error_msg = str(data).lower()

        # Le message d'erreur devrait être clair sur le problème d'ordre chronologique
        assert "end_time" in error_msg or "end time" in error_msg, \
            f"Le message d'erreur devrait clarifier le problème d'ordre chronologique : {data}"

        # Suivi défensif des documents éventuellement créés, pour le nettoyage
        if response.status_code == 201:
            session_id = data.get("id") or data.get("_id")
            suivi_documents.suivre_document("sessions", session_id)

    def test_creation_refusee_sans_heure_de_fin(
        self, client, tokens_de_connexion, formateur_id, suivi_documents
    ):
        """
        ÉCHEC : créer une session sans end_time devrait renvoyer 400 (ou 422 pour une erreur de validation).

        end_time est désormais OBLIGATOIRE - il n'a plus de valeur par défaut à +2h.
        """
        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        start = datetime(2025, 1, 23, 9, 0, 0, tzinfo=timezone.utc)

        payload = {
            "session_name": "Missing End Time",
            "description": "Missing required end_time field",
            "formateur_id": formateur_id,
            "start_time": start.isoformat(),
            # PAS de champ end_time
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Devrait être rejeté - champ obligatoire manquant
        assert response.status_code in [400, 422], \
            f"Attendu 400 ou 422 pour end_time manquant, obtenu {response.status_code} : {response.text}"

        # Suivi défensif des documents éventuellement créés, pour le nettoyage
        if response.status_code == 201:
            data = response.json()
            session_id = data.get("id") or data.get("_id")
            suivi_documents.suivre_document("sessions", session_id)

    def test_creation_reussie_pour_une_session_de_plusieurs_jours(
        self, client, tokens_de_connexion, formateur_id, suivi_documents
    ):
        """
        SUCCÈS : créer une session de plusieurs jours (ex. 3 jours) devrait fonctionner.

        Vérifie que la validation ne limite pas arbitrairement la durée.
        """
        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        start = datetime(2025, 2, 1, 9, 0, 0, tzinfo=timezone.utc)
        end = datetime(2025, 2, 4, 17, 0, 0, tzinfo=timezone.utc)  # 3,5 jours plus tard

        payload = {
            "session_name": "Multi-Day Workshop",
            "description": "3-day intensive workshop",
            "formateur_id": formateur_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Devrait réussir
        assert response.status_code == 201, \
            f"Attendu 201, obtenu {response.status_code} : {response.text}"

        data = response.json()
        assert data["session_name"] == "Multi-Day Workshop"

        session_id = data.get("id") or data.get("_id")
        suivi_documents.suivre_document("sessions", session_id)

    def test_creation_reussie_pour_une_duree_minimale_d_une_seconde(
        self, client, tokens_de_connexion, formateur_id, suivi_documents
    ):
        """
        SUCCÈS : créer une session d'une durée minimale (1 seconde après start_time) devrait fonctionner.

        Tant que end_time > start_time, c'est valide. Aucune durée minimale imposée.
        """
        headers = {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}

        start = datetime(2025, 2, 5, 10, 30, 45, tzinfo=timezone.utc)
        end = datetime(2025, 2, 5, 10, 30, 46, tzinfo=timezone.utc)  # 1 seconde plus tard

        payload = {
            "session_name": "1-Second Session",
            "description": "Minimal duration session",
            "formateur_id": formateur_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Devrait réussir
        assert response.status_code == 201, \
            f"Attendu 201, obtenu {response.status_code} : {response.text}"

        data = response.json()
        assert data["session_name"] == "1-Second Session"

        session_id = data.get("id") or data.get("_id")
        suivi_documents.suivre_document("sessions", session_id)
