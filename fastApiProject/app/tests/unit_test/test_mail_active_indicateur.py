"""
Tests : interrupteur MAIL_ENABLED.

Tant que MAIL_ENABLED n'est pas activé, aucun envoi réel (SES) ne doit être tenté, même si des
identifiants AWS sont présents dans l'environnement (cas réel : clés AWS posées mais aucun
domaine d'envoi vérifié). Tout doit retomber sur DryRunMailer, sans jamais lever d'erreur.
"""

import pytest
from app.services.mail_service import est_mail_active
from app.services.mailer import DryRunMailer
from app.services.user_service import UserService


def _faux_env_aws(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "fake")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "fake")  # pragma: allowlist secret
    monkeypatch.setenv("AWS_REGION", "eu-west-3")


def test_mail_desactive_par_defaut(monkeypatch):
    monkeypatch.delenv("MAIL_ENABLED", raising=False)
    assert est_mail_active() is False


@pytest.mark.parametrize("valeur", ["true", "TRUE", "1", "yes", "on"])
def test_valeurs_qui_activent_le_mail(monkeypatch, valeur):
    monkeypatch.setenv("MAIL_ENABLED", valeur)
    assert est_mail_active() is True


@pytest.mark.parametrize("valeur", ["false", "0", "", "no"])
def test_valeurs_qui_desactivent_le_mail(monkeypatch, valeur):
    monkeypatch.setenv("MAIL_ENABLED", valeur)
    assert est_mail_active() is False


def test_le_service_utilisateur_utilise_le_dryrun_si_mail_desactive_meme_avec_des_cles_aws(monkeypatch):
    _faux_env_aws(monkeypatch)
    monkeypatch.delenv("MAIL_ENABLED", raising=False)

    assert isinstance(UserService().mailer, DryRunMailer)


def test_l_envoi_du_mail_de_reinitialisation_ne_leve_jamais_d_erreur(monkeypatch):
    """Même si le fournisseur lève une erreur quelconque, l'action appelante n'est pas bloquée."""
    monkeypatch.delenv("MAIL_ENABLED", raising=False)

    def boom(self, to, subject, html, from_addr=None, timeout=10):
        raise Exception("domaine non vérifié")  # noqa: TRY002

    monkeypatch.setattr("app.services.mailer.dryrun.DryRunMailer.send_email", boom)

    assert UserService().envoyer_mail_reinitialisation_mot_de_passe("resetme@example.com") is False  # ne lève pas, renvoie False


def test_la_reinitialisation_envoie_le_lien_au_destinataire(monkeypatch):
    monkeypatch.delenv("MAIL_ENABLED", raising=False)
    envoi = {}

    def faux_envoi(self, to, subject, html, from_addr=None, timeout=10):
        envoi["destinataire"] = to
        envoi["sujet"] = subject
        envoi["html"] = html
        return {"dryrun_path": "/tmp/faux.html", "meta": {"to": to}}

    monkeypatch.setattr("app.services.mailer.dryrun.DryRunMailer.send_email", faux_envoi)
    service = UserService()

    resultat = service.envoyer_mail_reinitialisation_mot_de_passe("resetme@example.com", token="jeton-de-test")

    assert resultat is True
    assert envoi["destinataire"] == "resetme@example.com"
    assert envoi["sujet"] == "Configurer votre mot de passe - Bienvenue"
    lien = f"{service.frontend_base.rstrip('/')}/sign-up?session_token=jeton-de-test"
    assert f'href="{lien}"' in envoi["html"]
