"""Tests des droits sur les sessions selon le rôle : création, modification et suppression pour le
SuperAdmin, l'Admin et le Formateur."""

from datetime import datetime, timedelta, timezone

import pytest
from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST
from bson import ObjectId

MOT_DE_PASSE_FORMATEUR2 = "MotDePasseTest123!"  # pragma: allowlist secret


def _entetes(jeton):
    return {"Authorization": f"Bearer {jeton}"}


def _id_du_formateur_de_test(mongo_access):
    return str(mongo_access.users_db.find_one({"email": "test.formateur@test.com"})["_id"])


def _corps_de_session(formateur_id, nom, organization_id=str(ID_ORG_TEST)):
    start = datetime.now(timezone.utc)
    return {
        "session_name": nom,
        "start_time": start.isoformat(),
        "end_time": (start + timedelta(hours=2)).isoformat(),
        "formateur_id": formateur_id,
        "organization_id": organization_id,
        "group_id": str(ID_GROUPE_TEST)
    }


def _entetes_second_formateur(client, fabrique_utilisateur_en_base):
    """Crée un second formateur, non assigné aux sessions du test, et renvoie ses en-têtes."""
    formateur2 = fabrique_utilisateur_en_base(roles=["Formateur"], password=MOT_DE_PASSE_FORMATEUR2)
    connexion = client.post(
        "/auth/token",
        data={"username": formateur2["email"], "password": MOT_DE_PASSE_FORMATEUR2},
    )
    assert connexion.status_code == 200, connexion.text
    return _entetes(connexion.json()["access_token"])


def _inserer_session_autre_organisme(mongo_access, suivi_documents):
    """Insère directement en base une session d'un autre organisme et renvoie son identifiant.

    Insertion directe : l'API refuse (400) une session dont le groupe ou le formateur n'appartient
    pas à l'organisme demandé, même pour le SuperAdmin."""
    start = datetime.now(timezone.utc)
    inserted = mongo_access.sessions_collection.insert_one({
        "session_name": "Cross-Org Test",
        "start_time": start,
        "end_time": start + timedelta(hours=2),
        "formateur_id": _id_du_formateur_de_test(mongo_access),
        "formateur_name": "Formateur Test",
        "organization_id": str(ObjectId()),
        "group_id": str(ID_GROUPE_TEST),
        "model_allocation": [],
        "status": "En cours",
        "created_at": start,
        "updated_at": start,
    })
    suivi_documents.suivre_document("sessions", inserted.inserted_id)
    return str(inserted.inserted_id)


def _creer_session_du_formateur(client, tokens_de_connexion, mongo_access, suivi_documents):
    """Crée par l'API (en SuperAdmin) une session assignée au formateur de test et renvoie son identifiant."""
    response = client.post(
        "/sessions/create_session",
        json=_corps_de_session(_id_du_formateur_de_test(mongo_access), "Formateur A Session"),
        headers=_entetes(tokens_de_connexion["superadmin"]),
    )
    assert response.status_code == 201, response.text
    session_id = response.json()["_id"]
    suivi_documents.suivre_document("sessions", session_id)
    return session_id


def _existe(mongo_access, session_id):
    return mongo_access.sessions_collection.find_one({"_id": ObjectId(session_id)}) is not None


@pytest.mark.sessions
class TestRespectDesDroitsSurLesSessions:
    """Tests de l'application du RBAC sur les opérations CRUD de sessions."""

    def test_formateur_ne_peut_pas_creer_de_session_directement(self, client, tokens_de_connexion, mongo_access):
        """Le Formateur est refusé s'il crée une session directement : il doit cloner un modèle."""
        response = client.post(
            "/sessions/create_session",
            json=_corps_de_session(_id_du_formateur_de_test(mongo_access), "Direct Create Attempt"),
            headers=_entetes(tokens_de_connexion["formateur"]),
        )

        assert response.status_code == 403
        assert "cloner" in response.json()["detail"].lower()

    def test_admin_cree_ses_sessions_uniquement_dans_son_organisme(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        """L'organisme demandé par l'Admin est remplacé par le sien."""
        utilisateur_admin = mongo_access.users_db.find_one({"email": "test.admin@test.com"})
        corps = _corps_de_session(
            _id_du_formateur_de_test(mongo_access), "Admin Create Test", organization_id=str(ObjectId())
        )

        response = client.post("/sessions/create_session", json=corps, headers=_entetes(tokens_de_connexion["admin"]))

        assert response.status_code == 201, response.text
        suivi_documents.suivre_document("sessions", response.json()["_id"])
        assert response.json()["organization_id"] == str(utilisateur_admin["organism_id"])

    def test_admin_ne_touche_pas_a_une_session_d_un_autre_organisme(
        self, client, tokens_de_connexion, mongo_access, suivi_documents
    ):
        """Modification et suppression refusées (403) ; la session reste en base."""
        session_id = _inserer_session_autre_organisme(mongo_access, suivi_documents)
        entetes_admin = _entetes(tokens_de_connexion["admin"])

        update_response = client.put(
            f"/sessions/update/{session_id}", json={"description": "Hacked"}, headers=entetes_admin
        )
        assert update_response.status_code == 403
        assert "propre organisme" in update_response.json()["detail"]

        delete_response = client.delete(f"/sessions/delete/{session_id}", headers=entetes_admin)
        assert delete_response.status_code == 403
        assert "propre organisme" in delete_response.json()["detail"]
        assert _existe(mongo_access, session_id)

    def test_formateur_ne_touche_pas_a_la_session_d_un_autre_formateur(
        self, client, tokens_de_connexion, mongo_access, suivi_documents, fabrique_utilisateur_en_base
    ):
        """Un formateur non assigné : modification et suppression refusées (403) ; la session reste en base."""
        session_id = _creer_session_du_formateur(client, tokens_de_connexion, mongo_access, suivi_documents)
        formateur2_headers = _entetes_second_formateur(client, fabrique_utilisateur_en_base)

        update_response = client.put(
            f"/sessions/update/{session_id}", json={"description": "Hacked by formateur2"}, headers=formateur2_headers
        )
        assert update_response.status_code == 403, update_response.text
        assert "propres sessions" in update_response.json()["detail"]

        delete_response = client.delete(f"/sessions/delete/{session_id}", headers=formateur2_headers)
        assert delete_response.status_code == 403, delete_response.text
        assert "propres sessions" in delete_response.json()["detail"]
        assert _existe(mongo_access, session_id)

    def test_superadmin_modifie_une_session_de_n_importe_quel_organisme(
        self, client, tokens_de_connexion, mongo_access, suivi_documents
    ):
        """Le SuperAdmin modifie une session d'un autre organisme, sans restriction de cloisonnement."""
        session_id = _inserer_session_autre_organisme(mongo_access, suivi_documents)

        update_response = client.put(
            f"/sessions/update/{session_id}",
            json={"description": "Updated by SuperAdmin"},
            headers=_entetes(tokens_de_connexion["superadmin"]),
        )

        assert update_response.status_code == 200, update_response.text
        assert update_response.json()["description"] == "Updated by SuperAdmin"
