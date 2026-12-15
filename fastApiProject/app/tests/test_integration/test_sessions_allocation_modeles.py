"""
Test d'intégration : model_allocation est enregistré à la création d'une session et relu tel quel ;
sans allocation, la session relue a une liste vide.
"""

from datetime import datetime, timedelta, timezone

import pytest
from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST


def _creer_puis_relire(client, headers, mongo_access, suivi_documents, nom, allocation=None):
    formateur = mongo_access.users_db.find_one({"email": "test.formateur@test.com"})
    debut = datetime.now(timezone.utc)
    payload = {
        "session_name": nom,
        "description": "Allocation de modèles",
        "start_time": debut.isoformat(),
        "end_time": (debut + timedelta(hours=2)).isoformat(),
        "formateur_id": str(formateur["_id"]),
        "organization_id": str(ID_ORG_TEST),
        "group_id": str(ID_GROUPE_TEST),
    }
    if allocation is not None:
        payload["model_allocation"] = allocation

    creation = client.post("/sessions/create_session", json=payload, headers=headers)
    assert creation.status_code == 201, creation.text
    session_id = creation.json()["_id"]
    suivi_documents.suivre_document("sessions", session_id)

    lecture = client.get(f"/sessions/get/{session_id}", headers=headers)
    assert lecture.status_code == 200, lecture.text
    return lecture.json()


@pytest.mark.sessions
class TestAllocationDeModelesDesSessions:

    def test_creation_avec_allocation_de_modeles_puis_lecture(
        self, client, tokens_de_connexion, suivi_documents, mongo_access
    ):
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        allocation = ["gpt-4o-mini", "mistral-small"]

        session = _creer_puis_relire(
            client, headers, mongo_access, suivi_documents, "Session avec modèles", allocation
        )

        assert session["model_allocation"] == allocation

    def test_creation_sans_allocation_donne_une_liste_vide(
        self, client, tokens_de_connexion, suivi_documents, mongo_access
    ):
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        session = _creer_puis_relire(client, headers, mongo_access, suivi_documents, "Session sans modèle")

        assert session["model_allocation"] == []
