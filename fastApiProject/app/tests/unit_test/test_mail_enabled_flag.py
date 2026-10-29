"""
Tests : interrupteur MAIL_ENABLED.

Tant que MAIL_ENABLED n'est pas activé, aucun envoi réel (SES) ne doit être tenté, même si des
identifiants AWS sont présents dans l'environnement (cas réel : clés AWS posées mais aucun
domaine d'envoi vérifié). Tout doit retomber sur DryRunMailer, sans jamais lever d'erreur.
"""

from app.services.mail_service import is_mail_enabled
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

    assert UserService().send_password_reset_email("resetme@example.com") is False  # ne lève pas, renvoie False
