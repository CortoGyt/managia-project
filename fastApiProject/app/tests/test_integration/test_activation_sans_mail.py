"""
Tests d'intégration : lien d'activation renvoyé à l'admin quand l'envoi de mail est désactivé.

Sans domaine d'envoi vérifié (MAIL_ENABLED désactivé), personne ne reçoit le lien d'activation
`/sign-up?session_token=...` : il n'est écrit que dans logs/mail_dry_run. L'API le renvoie donc dans
`activation_path` à la personne qui gère l'utilisateur, pour qu'elle le transmette. Avec
MAIL_ENABLED=true, le lien part uniquement par mail et `activation_path` est absent.

Trois endroits :
1. POST /users/management/create
2. POST /users/management/send-password-reset/{email}
3. POST /organismes/ avec admin_assignment.mode = "create_new"
"""

from datetime import timedelta

from app.auth.oauth2 import creer_token_acces
from app.services.mailer import DryRunMailer

PREFIXE_LIEN = "/sign-up?session_token="


def _en_tetes(email: str) -> dict:
    token = creer_token_acces(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {token}"}


class TestLienDActivationSansMail:
    def test_creation_d_utilisateur_renvoie_le_lien_d_activation_si_mail_desactive(
        self, client, monkeypatch, fabrique_utilisateur_en_base, db_organisme_factory, suivi_documents
    ):
        monkeypatch.delenv("MAIL_ENABLED", raising=False)
        org = db_organisme_factory(org_code="ACTLINK1")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        new_email = f"activation_{org['_id']}@test.com"

        response = client.post(
            "/users/management/create",
            json={
                "email": new_email,
                "nom": "Test",
                "prenom": "Activation",
                "roles": ["Formé"],
                "organism_id": str(org["_id"]),
            },
            headers=_en_tetes(admin["email"]),
        )

        assert response.status_code == 201, response.text
        suivi_documents.suivre_document("utilisateurs", response.json().get("id") or response.json().get("_id"))
        assert response.json()["activation_path"].startswith(PREFIXE_LIEN)

    def test_creation_d_utilisateur_sans_lien_d_activation_si_mail_active(
        self, client, monkeypatch, fabrique_utilisateur_en_base, db_organisme_factory, suivi_documents
    ):
        monkeypatch.setenv("MAIL_ENABLED", "true")
        # Évite toute écriture disque (logs/mail_dry_run) : seul le contrat de réponse est testé.
        monkeypatch.setattr(DryRunMailer, "send_email", lambda self, **kwargs: None)
        org = db_organisme_factory(org_code="ACTLINK2")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        new_email = f"activation_{org['_id']}@test.com"

        response = client.post(
            "/users/management/create",
            json={
                "email": new_email,
                "nom": "Test",
                "prenom": "Activation",
                "roles": ["Formé"],
                "organism_id": str(org["_id"]),
            },
            headers=_en_tetes(admin["email"]),
        )

        assert response.status_code == 201, response.text
        suivi_documents.suivre_document("utilisateurs", response.json().get("id") or response.json().get("_id"))
        assert "activation_path" not in response.json()

    def test_reinitialisation_renvoie_le_lien_d_activation_si_mail_desactive(
        self, client, monkeypatch, fabrique_utilisateur_en_base, db_organisme_factory
    ):
        monkeypatch.delenv("MAIL_ENABLED", raising=False)
        org = db_organisme_factory(org_code="ACTLINK3")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        cible = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])

        response = client.post(
            f"/users/management/send-password-reset/{cible['email']}",
            headers=_en_tetes(admin["email"]),
        )

        assert response.status_code == 200, response.text
        data = response.json()
        assert data["simulated"] is True
        assert data["activation_path"].startswith(PREFIXE_LIEN)

    def test_reinitialisation_sans_lien_d_activation_si_mail_active(
        self, client, monkeypatch, fabrique_utilisateur_en_base, db_organisme_factory
    ):
        monkeypatch.setenv("MAIL_ENABLED", "true")
        # Évite toute écriture disque (logs/mail_dry_run) : seul le contrat de réponse est testé.
        monkeypatch.setattr(DryRunMailer, "send_email", lambda self, **kwargs: None)
        org = db_organisme_factory(org_code="ACTLINK4")
        admin = fabrique_utilisateur_en_base(roles=["Admin"], organism_id=org["_id"])
        cible = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])

        response = client.post(
            f"/users/management/send-password-reset/{cible['email']}",
            headers=_en_tetes(admin["email"]),
        )

        assert response.status_code == 200, response.text
        assert "activation_path" not in response.json()

    def test_creation_d_organisme_avec_nouvel_admin_renvoie_le_lien_d_activation_si_mail_desactive(
        self, client, monkeypatch, fabrique_utilisateur_en_base, suivi_documents
    ):
        monkeypatch.delenv("MAIL_ENABLED", raising=False)
        superadmin = fabrique_utilisateur_en_base(roles=["SuperAdmin"])
        admin_email = "nouvel.admin.activation@test.com"

        response = client.post(
            "/organismes/",
            json={
                "nom": "Organisme Lien Activation",
                "adresse": "1 rue du Test",
                "ville": "Paris",
                "code_postal": "75001",
                "contact": "contact@lien-activation.com",
                "org_code": "ACTLINK5",
                "admin_assignment": {
                    "mode": "create_new",
                    "email": admin_email,
                    "prenom": "Nouvel",
                    "nom": "Admin",
                },
            },
            headers=_en_tetes(superadmin["email"]),
        )

        assert response.status_code == 201, response.text
        data = response.json()
        suivi_documents.suivre_document("organismes", data["_id"])
        for admin_id in data.get("admin_ids", []):
            suivi_documents.suivre_document("utilisateurs", admin_id)
        assert data["activation_path"].startswith(PREFIXE_LIEN)
