"""Test du service utilisateur : la réinitialisation du mot de passe passe par le mailer Resend."""

from app.services.user_service import UserService


def test_la_reinitialisation_du_mot_de_passe_appelle_resend(monkeypatch):
    # Garantit l'absence d'identifiants AWS pour que UserService utilise DryRunMailer
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    monkeypatch.delenv("AWS_REGION", raising=False)

    called = {}

    def faux_envoi(self, to, subject, html, from_addr=None, timeout=10):
        called["to"] = to
        called["html"] = html
        return {"dryrun_path": "/tmp/fake.html", "meta": {"to": to}}

    monkeypatch.setattr("app.services.mailer.dryrun.DryRunMailer.send_email", faux_envoi)

    svc = UserService()
    svc.envoyer_mail_reinitialisation_mot_de_passe("resetme@example.com")

    assert called.get("to") == "resetme@example.com"
    assert "sign-up?session_token=" in called.get("html", "")
