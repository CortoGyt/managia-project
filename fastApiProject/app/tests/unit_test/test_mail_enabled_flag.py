"""
Tests : interrupteur MAIL_ENABLED.

Tant que MAIL_ENABLED n'est pas activé, aucun envoi réel (SES) ne doit être tenté, même si des
identifiants AWS sont présents dans l'environnement (cas réel : clés AWS posées mais aucun
domaine d'envoi vérifié). Tout doit retomber sur DryRunMailer, sans jamais lever d'erreur.
"""

from app.services.mail_service import MailService, is_mail_enabled
from app.services.mailer import DryRunMailer
from app.services.user_service import UserService


def _fake_aws_env(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "fake")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "fake")  # pragma: allowlist secret
    monkeypatch.setenv("AWS_REGION", "eu-west-3")


def test_mail_disabled_by_default(monkeypatch):
    monkeypatch.delenv("MAIL_ENABLED", raising=False)
    assert is_mail_enabled() is False


def test_mail_enabled_values(monkeypatch):
    for value in ("true", "TRUE", "1", "yes", "on"):
        monkeypatch.setenv("MAIL_ENABLED", value)
        assert is_mail_enabled() is True
    for value in ("false", "0", "", "no"):
        monkeypatch.setenv("MAIL_ENABLED", value)
        assert is_mail_enabled() is False


def test_mailservice_uses_dryrun_when_disabled_even_with_aws_keys(monkeypatch):
    _fake_aws_env(monkeypatch)
    monkeypatch.delenv("MAIL_ENABLED", raising=False)
    called = {}

    def fake_send(self, to, subject, html, from_addr=None, timeout=10):
        called["to"] = to
        return {"dryrun_path": "/tmp/fake.html", "meta": {"to": to}}

    monkeypatch.setattr("app.services.mailer.dryrun.DryRunMailer.send_email", fake_send)

    res = MailService().send_invite("user@example.com", "TestSession")

    assert called.get("to") == "user@example.com"
    assert "dryrun_path" in res["mail_response"]


def test_userservice_uses_dryrun_when_disabled_even_with_aws_keys(monkeypatch):
    _fake_aws_env(monkeypatch)
    monkeypatch.delenv("MAIL_ENABLED", raising=False)

    assert isinstance(UserService().mailer, DryRunMailer)


def test_send_password_reset_email_never_raises(monkeypatch):
    """Même si le fournisseur lève une erreur quelconque, l'action appelante n'est pas bloquée."""
    monkeypatch.delenv("MAIL_ENABLED", raising=False)

    def boom(self, to, subject, html, from_addr=None, timeout=10):
        raise Exception("domaine non vérifié")  # noqa: TRY002

    monkeypatch.setattr("app.services.mailer.dryrun.DryRunMailer.send_email", boom)

    UserService()._send_password_reset_email("resetme@example.com")  # ne doit pas lever
