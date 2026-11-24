"""
Tests : interrupteur MAIL_ENABLED.

Tant que MAIL_ENABLED n'est pas activé, aucun envoi réel (SES) ne doit être tenté, même si des
identifiants AWS sont présents dans l'environnement (cas réel : clés AWS posées mais aucun
domaine d'envoi vérifié). Tout doit retomber sur DryRunMailer, sans jamais lever d'erreur.
"""

from app.services.mail_service import est_mail_active
from app.services.mailer import DryRunMailer
from app.services.user_service import UserService


def _fake_aws_env(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "fake")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "fake")  # pragma: allowlist secret
    monkeypatch.setenv("AWS_REGION", "eu-west-3")


def test_mail_desactive_par_defaut(monkeypatch):
    monkeypatch.delenv("MAIL_ENABLED", raising=False)
    assert est_mail_active() is False


def test_valeurs_qui_activent_ou_desactivent_le_mail(monkeypatch):
    for value in ("true", "TRUE", "1", "yes", "on"):
        monkeypatch.setenv("MAIL_ENABLED", value)
        assert est_mail_active() is True
    for value in ("false", "0", "", "no"):
        monkeypatch.setenv("MAIL_ENABLED", value)
        assert est_mail_active() is False


def test_le_service_utilisateur_utilise_le_dryrun_si_mail_desactive_meme_avec_des_cles_aws(monkeypatch):
    _fake_aws_env(monkeypatch)
    monkeypatch.delenv("MAIL_ENABLED", raising=False)

    assert isinstance(UserService().mailer, DryRunMailer)


def test_l_envoi_du_mail_de_reinitialisation_ne_leve_jamais_d_erreur(monkeypatch):
    """Même si le fournisseur lève une erreur quelconque, l'action appelante n'est pas bloquée."""
    monkeypatch.delenv("MAIL_ENABLED", raising=False)

    def boom(self, to, subject, html, from_addr=None, timeout=10):
        raise Exception("domaine non vérifié")  # noqa: TRY002

    monkeypatch.setattr("app.services.mailer.dryrun.DryRunMailer.send_email", boom)

    assert UserService().envoyer_mail_reinitialisation_mot_de_passe("resetme@example.com") is False  # ne lève pas, renvoie False
