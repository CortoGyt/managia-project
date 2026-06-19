import os
from datetime import timedelta

from fastapi import HTTPException

from fastApiProject.app.auth.oauth2 import create_session_token
from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.services.mailer.dryrun import DryRunMailer

logger = get_logger(__name__)


class MailService:
    """High-level mail service: prefer SES when configured, otherwise write dry-run files.

    This service exposes a `send_invite(email, session_name)` method used by the
    application to send onboarding invitations. It does not depend on Mailgun.
    """

    def __init__(self):
        # Detect providers via environment variables.
        self.aws_key = os.environ.get("AWS_ACCESS_KEY_ID")
        self.aws_secret = os.environ.get("AWS_SECRET_ACCESS_KEY")
        self.aws_region = os.environ.get("AWS_REGION")
        # Host/IP used to build invite links when APP_BASE_URL not set
        self.domain = os.getenv("MAIL_HOST_IP", "127.0.0.1")

    def send_invite(self, email: str, session_name: str) -> dict:
        """Send an invitation email.

        Priority:
        1. AWS SES when AWS creds present
        2. DryRunMailer fallback (writes HTML to `logs/mail_dry_run`)
        """
        expires = timedelta(days=1)
        session_token = create_session_token(email=email, session_name=session_name, expires_delta=expires)
        base_url = os.getenv("APP_BASE_URL", f"https://{self.domain}")
        invite_link = f"{base_url}/sign-up?session_token={session_token}"
        subject = "Invitation à rejoindre notre plateforme"
        html = f"<p>Invitation: {invite_link}</p>"

        # 1) AWS SES path
        if self.aws_key and self.aws_secret and self.aws_region:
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
                logger.error(f"[MAIL][SES] Send failed: {e}")
                raise HTTPException(status_code=500, detail="Error communicating with SES")
            return {"message": "Invitation envoyée avec succès", "mail_response": resp}

        # 2) Dry-run fallback
        dry = DryRunMailer()
        rr = dry.send_email(to=email, subject=subject, html=html)
        return {"mail_response": rr, "message": "Invitation envoyée avec succès"}
