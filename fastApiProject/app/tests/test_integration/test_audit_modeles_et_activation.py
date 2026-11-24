"""
Journal d'audit : préférences de modèles d'un organisme, création d'un modèle, activation de compte et
mot de passe posé par un lien (nécessite la base de test).

Aucun mot de passe, jeton, endpoint ni option de fournisseur ne figure dans les traces.

Le logger de l'application ne propage pas vers la racine : la fixture branche la capture de pytest
directement sur les loggers des modules concernés.
"""

import logging
from datetime import timedelta

import pytest
from app.auth.oauth2 import creer_token_session

ID_MODELE = "audit-modele-001"
MOT_DE_PASSE = "NewStrongPass123"  # pragma: allowlist secret


@pytest.fixture
def journal_audit(caplog):
    journaux = [
        logging.getLogger("app.api.endpoints.preferences"),
        logging.getLogger("app.api.endpoints.models"),
        logging.getLogger("app.api.endpoints.finalize_auth"),
        logging.getLogger("app.services.auth_service"),
        logging.getLogger("app.services.preferences_service"),
    ]
    for journal in journaux:
        journal.addHandler(caplog.handler)
    yield caplog
    for journal in journaux:
        journal.removeHandler(caplog.handler)


@pytest.fixture
def organisme_audit(db_organisme_factory, mongo_access):
    """Organisme de test ; sa préférence de modèles, créée par la route, est supprimée à la fin."""
    organisme = db_organisme_factory(org_code="MODAUD")
    yield organisme
    mongo_access.preference_collection.delete_many({"organism_id": organisme["_id"]})


@pytest.fixture
def modele_nettoye(mongo_access):
    mongo_access.db["models_config_db"].delete_many({"model_id": ID_MODELE})
    yield
    mongo_access.db["models_config_db"].delete_many({"model_id": ID_MODELE})


def _ligne(journal, action, cible=None):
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


def _jeton(email, nom="invite"):
    return creer_token_session(email=email, session_name=nom, expires_delta=timedelta(days=1))


class TestAuditDesPreferencesDeModeles:
    def test_la_modification_des_modeles_autorises_est_tracee(
        self, client, entetes_superadmin, organisme_audit, journal_audit
    ):
        identifiant = str(organisme_audit["_id"])

        reponse = client.put(
            f"/organismes/{identifiant}/preferences",
            json={"allowed_models": ["mistral-small"]},
            headers=entetes_superadmin,
        )
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "MODEL_PREFERENCES_UPDATE", identifiant)
        assert f"Organisme : {identifiant}" in ligne
        assert "allowed_models=mistral-small" in ligne
        assert "Résultat : SUCCESS" in ligne
        # Les anciennes lignes libres n'existent plus
        assert "Préférences mises à jour" not in journal_audit.text

    def test_un_modele_invalide_est_trace_comme_echec(
        self, client, entetes_superadmin, organisme_audit, journal_audit
    ):
        identifiant = str(organisme_audit["_id"])

        reponse = client.put(
            f"/organismes/{identifiant}/preferences",
            json={"allowed_models": ["modele-inexistant"]},
            headers=entetes_superadmin,
        )
        assert reponse.status_code == 400, reponse.text

        ligne = _ligne(journal_audit, "MODEL_PREFERENCES_UPDATE", identifiant)
        assert "Résultat : FAILURE" in ligne
        assert "allowed_models=modele-inexistant" in ligne


class TestAuditDeLaCreationDeModele:
    def test_la_creation_d_un_modele_est_tracee_sans_endpoint_ni_options(
        self, client, entetes_superadmin, modele_nettoye, journal_audit
    ):
        reponse = client.post(
            "/models/",
            json={
                "name": "Modèle d'audit",
                "provider": "audit-fournisseur",
                "model_id": ID_MODELE,
                "model_path": ID_MODELE,
                "endpoint": "https://api.audit-fournisseur.example/v1",
                "type": "text",
                "is_active": False,
                "options": {"cle_interne": "valeur-secrete"},
            },
            headers=entetes_superadmin,
        )
        assert reponse.status_code == 201, reponse.text

        ligne = _ligne(journal_audit, "MODEL_CREATE", ID_MODELE)
        assert "provider=audit-fournisseur" in ligne
        assert "type=text" in ligne
        assert f"id={reponse.json()['id']}" in ligne
        assert "api.audit-fournisseur.example" not in ligne
        assert "valeur-secrete" not in ligne


class TestAuditDeLActivationDeCompte:
    def test_l_activation_d_un_compte_est_tracee(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, journal_audit
    ):
        organisme = db_organisme_factory(org_code="MODAUD2")
        utilisateur = fabrique_utilisateur_en_base(
            organism_id=organisme["_id"],
            hashed_password="PENDING",  # pragma: allowlist secret
            is_active=False,
            is_configured=False,
        )
        jeton = _jeton(utilisateur["email"])

        reponse = client.post("/auth/finalize-signup", json={"token": jeton, "password": MOT_DE_PASSE})
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "USER_PASSWORD_SET", utilisateur["email"])
        assert f"Acteur : {utilisateur['email']}" in ligne
        assert f"Organisme : {organisme['_id']}" in ligne
        assert "type=activation" in ligne
        assert "Résultat : SUCCESS" in ligne
        # Ni mot de passe ni jeton dans le journal
        assert MOT_DE_PASSE not in journal_audit.text
        assert jeton not in journal_audit.text

    def test_la_reinitialisation_du_mot_de_passe_est_tracee(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, journal_audit
    ):
        organisme = db_organisme_factory(org_code="MODAUD3")
        utilisateur = fabrique_utilisateur_en_base(organism_id=organisme["_id"])
        jeton = _jeton(utilisateur["email"], nom="password_reset")

        reponse = client.post("/auth/finalize-signup", json={"token": jeton, "password": MOT_DE_PASSE})
        assert reponse.status_code == 200, reponse.text

        ligne = _ligne(journal_audit, "USER_PASSWORD_SET", utilisateur["email"])
        assert "type=reinitialisation" in ligne
        assert f"Organisme : {organisme['_id']}" in ligne

    def test_un_lien_invalide_est_trace_comme_echec_avec_l_adresse_ip(self, client, journal_audit):
        jeton_invalide = "ceci-n-est-pas-un-jeton"

        reponse = client.post("/auth/finalize-signup", json={"token": jeton_invalide, "password": MOT_DE_PASSE})
        assert reponse.status_code == 400, reponse.text

        ligne = _ligne(journal_audit, "USER_PASSWORD_SET", "Acteur : inconnu")
        assert "Résultat : FAILURE" in ligne
        assert "ip=" in ligne
        assert jeton_invalide not in journal_audit.text
        assert MOT_DE_PASSE not in journal_audit.text
