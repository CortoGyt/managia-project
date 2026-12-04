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
    def test_la_creation_d_un_groupe_est_tracee(self, client_authentifie, org_id_str, suivi_documents, journal_audit):
        reponse = client_authentifie.post("/groups/create", json={"name": "Groupe audit création", "organism_id": org_id_str})
        assert reponse.status_code == 201, reponse.text
        suivi_documents.suivre_document("groupe", reponse.json()["_id"])

        assert "[AUDIT] GROUP_CREATE" in journal_audit.text
        assert "Cible : Groupe audit création" in journal_audit.text
        assert "Résultat : SUCCESS" in journal_audit.text

    def test_le_renommage_d_un_groupe_est_trace(self, client_authentifie, fabrique_groupe_en_base, org_id_str, journal_audit):
        groupe = fabrique_groupe_en_base(organism_id=org_id_str, membres=[])

        reponse = client_authentifie.put(f"/groups/{groupe['_id']}", json={"name": "Groupe renommé"})
        assert reponse.status_code == 200, reponse.text

        assert "[AUDIT] GROUP_UPDATE" in journal_audit.text
        assert "fields_changed=name" in journal_audit.text

    def test_un_champ_renvoye_a_l_identique_n_apparait_pas_dans_la_trace(
        self, client_authentifie, fabrique_groupe_en_base, org_id_str, journal_audit
    ):
        groupe = fabrique_groupe_en_base(organism_id=org_id_str, membres=[])

        reponse = client_authentifie.put(f"/groups/{groupe['_id']}", json={"name": "Groupe renommé bis", "membres": []})
        assert reponse.status_code == 200, reponse.text

        # « name | » et non « name,membres | » : la liste vide renvoyée telle quelle n'est pas un changement
        assert "fields_changed=name |" in journal_audit.text

    def test_la_suppression_d_un_groupe_est_tracee(self, client_authentifie, fabrique_groupe_en_base, org_id_str, journal_audit):
        groupe = fabrique_groupe_en_base(organism_id=org_id_str, membres=[])

        reponse = client_authentifie.delete(f"/groups/{groupe['_id']}")
        assert reponse.status_code == 200, reponse.text

        assert "[AUDIT] GROUP_DELETE" in journal_audit.text
        assert f"Cible : {groupe['name']} ({groupe['_id']})" in journal_audit.text
        assert f"Organisme : {org_id_str}" in journal_audit.text

    def test_l_ajout_et_le_retrait_d_un_membre_sont_traces(
        self, client_authentifie, fabrique_utilisateur_en_base, fabrique_groupe_en_base, org_id_str, journal_audit
    ):
        groupe = fabrique_groupe_en_base(organism_id=org_id_str, membres=[])
        membre = fabrique_utilisateur_en_base(organism_id=org_id_str)
        identifiant = str(membre["_id"])

        ajout = client_authentifie.post(f"/groups/{groupe['_id']}/members/{identifiant}")
        assert ajout.status_code == 200, ajout.text
        retrait = client_authentifie.delete(f"/groups/{groupe['_id']}/members/{identifiant}")
        assert retrait.status_code == 200, retrait.text

        assert "[AUDIT] GROUP_MEMBER_ADD" in journal_audit.text
        assert "[AUDIT] GROUP_MEMBER_REMOVE" in journal_audit.text
        assert f"user_id={identifiant}" in journal_audit.text

    def test_un_echec_est_trace_puis_l_erreur_est_relancee(
        self, client_authentifie, objectid_valide_mais_absent, journal_audit
    ):
        reponse = client_authentifie.put(f"/groups/{objectid_valide_mais_absent}", json={"name": "Inexistant"})
        assert reponse.status_code == 404, reponse.text

        assert "[AUDIT] GROUP_UPDATE" in journal_audit.text
        assert "Résultat : FAILURE" in journal_audit.text


class TestAuditCreationDeCompte:
    def test_la_creation_d_un_superadmin_par_register_est_tracee(
        self, client, tokens_de_connexion, mongo_access, suivi_documents, journal_audit
    ):
        entetes = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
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
        suivre_utilisateurs_par_email(mongo_access, suivi_documents, [adresse])

        assert "[AUDIT] USER_CREATE" in journal_audit.text
        assert f"Cible : {adresse}" in journal_audit.text
        assert "roles=SuperAdmin" in journal_audit.text

    def test_la_route_de_suppression_en_double_n_existe_plus(self, client, tokens_de_connexion, objectid_valide_mais_absent):
        entetes = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}

        reponse = client.delete(f"/users/delete/{objectid_valide_mais_absent}", headers=entetes)

        assert reponse.status_code in (404, 405), reponse.text
