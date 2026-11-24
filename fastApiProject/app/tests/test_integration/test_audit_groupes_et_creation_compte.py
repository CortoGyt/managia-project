"""
Journal d'audit : les groupes, la création d'un compte par /users/inscrire_utilisateur et la route de suppression
en double qui n'existe plus (nécessite la base de test).

Le logger de l'application ne propage pas vers la racine : la fixture branche la capture de pytest
directement sur les loggers des deux modules.
"""

import logging
from datetime import datetime

import pytest
from app.tests.conftest import suivre_utilisateurs_par_email


@pytest.fixture
def journal_audit(caplog):
    journaux = [logging.getLogger("app.api.endpoints.groups"), logging.getLogger("app.api.endpoints.users")]
    for journal in journaux:
        journal.addHandler(caplog.handler)
    yield caplog
    for journal in journaux:
        journal.removeHandler(caplog.handler)


class TestAuditDesGroupes:
    def test_la_creation_d_un_groupe_est_tracee(self, authenticated_client, org_id_str, doc_tracker, journal_audit):
        reponse = authenticated_client.post("/groups/create", json={"name": "Groupe audit création", "organism_id": org_id_str})
        assert reponse.status_code == 201, reponse.text
        doc_tracker.suivre_document("groupe", reponse.json()["_id"])

        assert "[AUDIT] GROUP_CREATE" in journal_audit.text
        assert "Cible : Groupe audit création" in journal_audit.text
        assert "Résultat : SUCCESS" in journal_audit.text

    def test_le_renommage_d_un_groupe_est_trace(self, authenticated_client, db_group_factory, org_id_str, journal_audit):
        groupe = db_group_factory(organism_id=org_id_str, membres=[])

        reponse = authenticated_client.put(f"/groups/{groupe['_id']}", json={"name": "Groupe renommé"})
        assert reponse.status_code == 200, reponse.text

        assert "[AUDIT] GROUP_UPDATE" in journal_audit.text
        assert "fields_changed=name" in journal_audit.text

    def test_la_suppression_d_un_groupe_est_tracee(self, authenticated_client, db_group_factory, org_id_str, journal_audit):
        groupe = db_group_factory(organism_id=org_id_str, membres=[])

        reponse = authenticated_client.delete(f"/groups/{groupe['_id']}")
        assert reponse.status_code == 200, reponse.text

        assert "[AUDIT] GROUP_DELETE" in journal_audit.text
        assert f"Cible : {groupe['_id']}" in journal_audit.text

    def test_l_ajout_et_le_retrait_d_un_membre_sont_traces(
        self, authenticated_client, db_user_factory, db_group_factory, org_id_str, journal_audit
    ):
        groupe = db_group_factory(organism_id=org_id_str, membres=[])
        membre = db_user_factory(organism_id=org_id_str)
        identifiant = str(membre["_id"])

        ajout = authenticated_client.post(f"/groups/{groupe['_id']}/members/{identifiant}")
        assert ajout.status_code == 200, ajout.text
        retrait = authenticated_client.delete(f"/groups/{groupe['_id']}/members/{identifiant}")
        assert retrait.status_code == 200, retrait.text

        assert "[AUDIT] GROUP_MEMBER_ADD" in journal_audit.text
        assert "[AUDIT] GROUP_MEMBER_REMOVE" in journal_audit.text
        assert f"user_id={identifiant}" in journal_audit.text

    def test_un_echec_est_trace_puis_l_erreur_est_relancee(
        self, authenticated_client, valid_but_missing_objectid, journal_audit
    ):
        reponse = authenticated_client.put(f"/groups/{valid_but_missing_objectid}", json={"name": "Inexistant"})
        assert reponse.status_code == 404, reponse.text

        assert "[AUDIT] GROUP_UPDATE" in journal_audit.text
        assert "Résultat : FAILURE" in journal_audit.text


class TestAuditCreationDeCompte:
    def test_la_creation_d_un_superadmin_par_register_est_tracee(
        self, client, login_tokens, mongo_access, doc_tracker, journal_audit
    ):
        entetes = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        adresse = f"superadmin_audit_{int(datetime.now().timestamp())}@example.com"

        reponse = client.post(
            "/users/register",
            json={
                "email": adresse,
                "nom": "Test",
                "prenom": "Audit",
                "hashed_password": "SecurePassword123!",  # pragma: allowlist secret
                "roles": ["SuperAdmin"],
            },
            headers=entetes,
        )
        assert reponse.status_code in [200, 201], reponse.text
        suivre_utilisateurs_par_email(mongo_access, doc_tracker, [adresse])

        assert "[AUDIT] USER_CREATE" in journal_audit.text
        assert f"Cible : {adresse}" in journal_audit.text
        assert "roles=SuperAdmin" in journal_audit.text

    def test_la_route_de_suppression_en_double_n_existe_plus(self, client, login_tokens, valid_but_missing_objectid):
        entetes = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        reponse = client.delete(f"/users/delete/{valid_but_missing_objectid}", headers=entetes)

        assert reponse.status_code in (404, 405), reponse.text
