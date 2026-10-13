import os
from datetime import timedelta

from app.auth.oauth2 import create_session_token
from app.core.logger import get_logger
from app.services.mailer.dryrun import DryRunMailer
from fastapi import HTTPException

logger = get_logger(__name__)


def is_mail_enabled() -> bool:
    """Interrupteur global d'envoi de mail réel (SES).

    Désactivé par défaut (MAIL_ENABLED absent ou falsy) : tant qu'aucun domaine d'envoi n'est
    configuré/vérifié, toute tentative d'envoi réel échouerait. Le code d'envoi reste en place,
    mais tout bascule sur DryRunMailer (écriture de l'email dans logs/mail_dry_run), même si des
    identifiants AWS sont présents dans l'environnement.
    Pour réactiver l'envoi réel : MAIL_ENABLED=true (+ identifiants AWS + domaine vérifié).
    """
    return os.getenv("MAIL_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")


def build_activation_path(email: str, session_name: str = "password_reset") -> str:
    """Chemin relatif du lien d'activation / réinitialisation : `/sign-up?session_token=...`.

    Chemin relatif volontairement : le front le préfixe avec sa propre origine (window.location.origin),
    ce qui évite de dépendre de FRONTEND_BASE_URL (dont la valeur par défaut pointe vers l'IP de prod).
    Même token que celui envoyé par mail (valable 1 jour).
    """
    token = create_session_token(email=email, session_name=session_name, expires_delta=timedelta(days=1))
    return f"/sign-up?session_token={token}"


class MailService:
    """Service de mail de haut niveau : privilégie SES quand configuré, sinon écrit des fichiers de simulation.

    Ce service expose une méthode `send_invite(email, session_name)` utilisée par
    l'application pour envoyer les invitations d'onboarding. Il ne dépend pas de Mailgun.
    """

    def __init__(self):
        # Détecte les fournisseurs via les variables d'environnement.
        self.aws_key = os.environ.get("AWS_ACCESS_KEY_ID")
        self.aws_secret = os.environ.get("AWS_SECRET_ACCESS_KEY")
        self.aws_region = os.environ.get("AWS_REGION")
        # Hôte/IP utilisé pour construire les liens d'invitation si APP_BASE_URL n'est pas défini
        self.domain = os.getenv("MAIL_HOST_IP", "127.0.0.1")

    def send_invite(self, email: str, session_name: str) -> dict:
        """Envoie un email d'invitation.

        Priorité :
        1. AWS SES si MAIL_ENABLED=true ET les identifiants AWS sont présents
        2. Repli sur DryRunMailer (écrit le HTML dans `logs/mail_dry_run`), y compris quand
           MAIL_ENABLED est désactivé, quels que soient les identifiants AWS présents
        """
        expires = timedelta(days=1)
        session_token = create_session_token(email=email, session_name=session_name, expires_delta=expires)
        base_url = os.getenv("APP_BASE_URL", f"https://{self.domain}")
        invite_link = f"{base_url}/sign-up?session_token={session_token}"
        subject = "Invitation à rejoindre notre plateforme"
        html = f"<p>Invitation: {invite_link}</p>"

        # 1) Chemin AWS SES (uniquement si l'envoi est explicitement activé)
        if is_mail_enabled() and self.aws_key and self.aws_secret and self.aws_region:
            try:
                import boto3
                from botocore.exceptions import ClientError

                client = boto3.client("ses", region_name=self.aws_region)
                resp = client.send_email(
                    Source=os.getenv("SES_FROM_EMAIL", f"no-reply@{self.domain}"),
                    Destination={"ToAddresses": [email]},
                    Message={
                        "Subject": {"Data": subject, "Charset": "UTF-8"},
                        "Body": {"Html": {"Data": html, "Charset": "UTF-8"}},
                    },
                )
            except ClientError as e:
                logger.error(f"[MAIL][SES] Échec de l'envoi : {e}")
                raise HTTPException(status_code=500, detail="Erreur de communication avec SES")
            return {"message": "Invitation envoyée avec succès", "mail_response": resp}

        # 2) Repli en simulation
        dry = DryRunMailer()
        rr = dry.send_email(to=email, subject=subject, html=html)
        return {"mail_response": rr, "message": "Invitation envoyée avec succès"}
