"""
Journal d'audit des sessions, des templates de session, des groupes supprimés et des commentaires
supprimés (nécessite la base de test) : nom et organisme dans les traces, valeurs des seuls champs
courts sur une modification, trace d'échec quand l'action échoue.
"""

import logging
from datetime import datetime, timezone

import pytest
from app.tests.conftest import ID_GROUPE_TEST, ID_ORG_TEST
from bson import ObjectId


@pytest.fixture
def journal_audit(caplog):
    journaux = [
        logging.getLogger("app.api.endpoints.sessions"),
        logging.getLogger("app.api.endpoints.session_templates"),
        logging.getLogger("app.api.endpoints.groups"),
        logging.getLogger("app.api.endpoints.comments"),
    ]
    for journal in journaux:
        journal.addHandler(caplog.handler)
    caplog.set_level(logging.INFO)
    yield caplog
    for journal in journaux:
        journal.removeHandler(caplog.handler)


@pytest.fixture
def entetes_admin(tokens_de_connexion):
    return {"Authorization": f"Bearer {tokens_de_connexion['admin']}"}


@pytest.fixture
def entetes_superadmin(tokens_de_connexion):
    return {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}


@pytest.fixture
def formateur_id(preparer_utilisateurs_de_test):
    return str(preparer_utilisateurs_de_test["formateur"]["_id"])


def _ligne(journal, action: str, contenu: str | None = None) -> str:
    """Dernière ligne d'audit de l'action (et contenant le texte donné, s'il l'est)."""
    trouvee = None
    for ligne in journal.text.splitlines():
        if f"[AUDIT] {action} " not in ligne:
            continue
        if contenu is not None and contenu not in ligne:
            continue
        trouvee = ligne
    assert trouvee is not None, f"Aucune trace {action} dans le journal :\n{journal.text}"
    return trouvee


def _creer_session(client, entetes, formateur_id, suivi_documents, nom):
    reponse = client.post(
        "/sessions/create_session",
        json={
            "session_name": nom,
            "description": "Texte libre à ne jamais recopier dans les journaux",
            "formateur_id": formateur_id,
            "start_time": datetime(2030, 1, 20, 9, 0, tzinfo=timezone.utc).isoformat(),
            "end_time": datetime(2030, 1, 20, 11, 0, tzinfo=timezone.utc).isoformat(),
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        },
        headers=entetes,
    )
    assert reponse.status_code == 201, reponse.text
    session = reponse.json()
    session_id = session.get("id") or session.get("_id")
    suivi_documents.suivre_document("sessions", session_id)
    return session_id


class TestAuditDesSessions:
    def test_la_creation_d_une_session_trace_son_nom_et_son_organisme(
        self, client, entetes_admin, formateur_id, suivi_documents, journal_audit
    ):
        session_id = _creer_session(client, entetes_admin, formateur_id, suivi_documents, "Audit création session")

        ligne = _ligne(journal_audit, "SESSION_CREATE", session_id)
        assert "Audit création session" in ligne
        assert f"Organisme : {ID_ORG_TEST}" in ligne
        assert "Résultat : SUCCESS" in ligne

    def test_la_modification_trace_les_dates_mais_jamais_la_description(
        self, client, entetes_admin, formateur_id, suivi_documents, journal_audit
    ):
        session_id = _creer_session(client, entetes_admin, formateur_id, suivi_documents, "Audit modification session")

        reponse = client.put(
            f"/sessions/update/{session_id}",
            json={
                "end_time": datetime(2030, 1, 20, 12, 0, tzinfo=timezone.utc).isoformat(),
                "description": "Nouvelle description confidentielle",
            },
            headers=entetes_admin,
        )

        assert reponse.status_code == 200, reponse.text
        ligne = _ligne(journal_audit, "SESSION_UPDATE", session_id)
        assert "end_time=2030-01-20T12:00:00+00:00" in ligne
        assert "description" in ligne
        assert "Nouvelle description confidentielle" not in ligne

    def test_la_suppression_d_une_session_trace_son_nom_et_son_organisme(
        self, client, entetes_admin, formateur_id, suivi_documents, journal_audit
    ):
        session_id = _creer_session(client, entetes_admin, formateur_id, suivi_documents, "Audit suppression session")

        reponse = client.delete(f"/sessions/delete/{session_id}", headers=entetes_admin)

        assert reponse.status_code == 200, reponse.text
        ligne = _ligne(journal_audit, "SESSION_DELETE", session_id)
        assert "Audit suppression session" in ligne
        assert f"Organisme : {ID_ORG_TEST}" in ligne

    def test_la_suppression_d_une_session_inexistante_trace_un_echec(self, client, entetes_admin, journal_audit):
        identifiant = str(ObjectId())

        reponse = client.delete(f"/sessions/delete/{identifiant}", headers=entetes_admin)

        assert reponse.status_code == 404, reponse.text
        ligne = _ligne(journal_audit, "SESSION_DELETE", identifiant)
        assert "Résultat : FAILURE" in ligne


class TestAuditDesTemplatesGroupesEtCommentaires:
    def test_le_clonage_d_un_template_trace_la_session_creee(
        self, client, entetes_admin, formateur_id, suivi_documents, journal_audit
    ):
        reponse = client.post(
            "/session-templates/create",
            json={
                "name": "Template audit clonage",
                "template_type": "text_course",
                "default_duration": 60,
                "organization_id": str(ID_ORG_TEST),
            },
            headers=entetes_admin,
        )
        assert reponse.status_code == 201, reponse.text
        template_id = reponse.json().get("id") or reponse.json().get("_id")
        suivi_documents.suivre_document("session_templates", template_id)
        assert "Template audit clonage" in _ligne(journal_audit, "SESSION_TEMPLATE_CREATE", template_id)

        reponse = client.post(
            f"/session-templates/{template_id}/clone",
            json={
                "group_id": str(ID_GROUPE_TEST),
                "formateur_id": formateur_id,
                "start_time": datetime(2030, 2, 3, 9, 0, tzinfo=timezone.utc).isoformat(),
                "session_name": "Session clonée audit",
            },
            headers=entetes_admin,
        )

        assert reponse.status_code == 201, reponse.text
        session_id = reponse.json().get("id") or reponse.json().get("_id")
        suivi_documents.suivre_document("sessions", session_id)
        ligne = _ligne(journal_audit, "SESSION_TEMPLATE_CLONE", template_id)
        assert f"session_id={session_id}" in ligne
        assert f"Organisme : {ID_ORG_TEST}" in ligne

    def test_la_suppression_d_un_groupe_trace_son_nom_et_son_organisme(
        self, client, entetes_superadmin, suivi_documents, journal_audit
    ):
        reponse = client.post(
            "/groups/create",
            json={"name": "Groupe audit suppression", "organism_id": str(ID_ORG_TEST)},
            headers=entetes_superadmin,
        )
        assert reponse.status_code == 201, reponse.text
        groupe_id = reponse.json().get("id") or reponse.json().get("_id")
        suivi_documents.suivre_document("groupe", groupe_id)

        reponse = client.delete(f"/groups/{groupe_id}", headers=entetes_superadmin)

        assert reponse.status_code == 200, reponse.text
        ligne = _ligne(journal_audit, "GROUP_DELETE", groupe_id)
        assert "Groupe audit suppression" in ligne
        assert f"Organisme : {ID_ORG_TEST}" in ligne

    def test_la_suppression_d_un_commentaire_trace_son_titre_et_son_organisme(
        self, client, entetes_superadmin, mongo_access, suivi_documents, journal_audit
    ):
        insertion = mongo_access.commentaire_collection.insert_one({
            "user_email": "audit.commentaire@test.com",
            "organism_id": str(ID_ORG_TEST),
            "titre": "Commentaire audit suppression",
            "rating": 3,
            "contenu": "Contenu à ne pas recopier",
        })
        commentaire_id = str(insertion.inserted_id)
        suivi_documents.suivre_document("commentaire", commentaire_id)

        reponse = client.delete(f"/comments/{commentaire_id}", headers=entetes_superadmin)

        assert reponse.status_code == 200, reponse.text
        ligne = _ligne(journal_audit, "COMMENT_DELETE", commentaire_id)
        assert "Commentaire audit suppression" in ligne
        assert f"Organisme : {ID_ORG_TEST}" in ligne
        assert "Contenu à ne pas recopier" not in ligne
