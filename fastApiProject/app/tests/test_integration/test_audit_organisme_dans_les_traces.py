"""
Journal d'audit : l'organisme figure dans les traces de modification, désactivation, suppression et
réinitialisation de mot de passe d'un utilisateur, ainsi que dans celles de connexion et de déconnexion
(nécessite la base de test).

Le logger de l'application ne propage pas vers la racine : la fixture branche la capture de pytest
directement sur les loggers des deux modules.
"""

import logging
from datetime import timedelta

import pytest
from app.auth.oauth2 import creer_token_acces


def _entetes(email: str) -> dict:
    jeton = creer_token_acces(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {jeton}"}


@pytest.fixture
def journal_audit(caplog):
    journaux = [
        logging.getLogger("app.api.endpoints.users_management"),
        logging.getLogger("app.api.endpoints.login"),
    ]
    for journal in journaux:
        journal.addHandler(caplog.handler)
    yield caplog
    for journal in journaux:
        journal.removeHandler(caplog.handler)


def _ligne(journal, action: str, cible: str | None = None) -> str:
    """Dernière ligne d'audit de l'action (et de la cible, si elle est donnée)."""
    trouvee = None
    for ligne in journal.text.splitlines():
        if f"[AUDIT] {action}" not in ligne:
            continue
        if cible is not None and cible not in ligne:
            continue
        trouvee = ligne
    assert trouvee is not None, f"Aucune trace {action} dans le journal :\n{journal.text}"
    return trouvee


class TestOrganismeDansLesTraces:
    def test_la_modification_d_un_utilisateur_indique_son_organisme(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, journal_audit
    ):
        org = db_organisme_factory(org_code="AUDORG1")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        cible = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])

        reponse = client.put(
            f"/users/management/update/{cible['email']}",
            json={"is_active": True},
            headers=_entetes(admin["email"]),
        )
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "USER_UPDATE", cible["email"])
        assert f"Organisme : {org['_id']}" in ligne
        assert "Résultat : SUCCESS" in ligne
        assert "fields_changed=is_active" in ligne

    def test_la_desactivation_d_un_utilisateur_indique_son_organisme(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, journal_audit
    ):
        org = db_organisme_factory(org_code="AUDORG2")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        cible = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])

        reponse = client.post(
            f"/users/management/set_inactive/{cible['email']}",
            headers=_entetes(admin["email"]),
        )
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "USER_UPDATE", cible["email"])
        assert f"Organisme : {org['_id']}" in ligne
        assert "field_changed=is_active" in ligne

    def test_la_suppression_d_un_utilisateur_indique_son_organisme(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, journal_audit
    ):
        org = db_organisme_factory(org_code="AUDORG3")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        cible = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])

        reponse = client.delete(
            f"/users/management/delete/{cible['email']}",
            headers=_entetes(admin["email"]),
        )
        assert reponse.status_code == 200, reponse.text

        # Le compte n'existe plus après l'action : l'organisme a donc été lu avant
        ligne = _ligne(journal_audit, "USER_DELETE", cible["email"])
        assert f"Organisme : {org['_id']}" in ligne
        assert "Résultat : SUCCESS" in ligne

    def test_la_reinitialisation_du_mot_de_passe_indique_l_organisme(
        self, client, monkeypatch, fabrique_utilisateur_en_base, db_organisme_factory, journal_audit
    ):
        monkeypatch.delenv("MAIL_ENABLED", raising=False)
        org = db_organisme_factory(org_code="AUDORG4")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        cible = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])

        reponse = client.post(
            f"/users/management/send-password-reset/{cible['email']}",
            headers=_entetes(admin["email"]),
        )
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "USER_PASSWORD_RESET", cible["email"])
        assert f"Organisme : {org['_id']}" in ligne

    def test_un_echec_sur_un_compte_inconnu_est_trace_sans_organisme(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, journal_audit
    ):
        org = db_organisme_factory(org_code="AUDORG5")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        inconnu = "personne.inconnue.audit@test.com"

        reponse = client.delete(
            f"/users/management/delete/{inconnu}",
            headers=_entetes(admin["email"]),
        )
        assert reponse.status_code == 404, reponse.text

        ligne = _ligne(journal_audit, "USER_DELETE", inconnu)
        assert "Résultat : FAILURE" in ligne
        assert "Organisme :" not in ligne

    def test_la_connexion_et_la_deconnexion_indiquent_l_organisme(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, journal_audit
    ):
        org = db_organisme_factory(org_code="AUDORG6")
        utilisateur = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])

        connexion = client.post(
            "/auth/token",
            data={"username": utilisateur["email"], "password": "TestPassword123!"},  # pragma: allowlist secret
        )
        assert connexion.status_code == 200, connexion.text
        ligne = _ligne(journal_audit, "USER_LOGIN", utilisateur["email"])
        assert f"Organisme : {org['_id']}" in ligne

        deconnexion = client.post("/auth/logout", headers=_entetes(utilisateur["email"]))
        assert deconnexion.status_code == 200, deconnexion.text
        ligne = _ligne(journal_audit, "USER_LOGOUT", utilisateur["email"])
        assert f"Organisme : {org['_id']}" in ligne
