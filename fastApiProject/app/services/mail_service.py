import os
from datetime import timedelta

from fastapi import HTTPException

from app.auth.oauth2 import create_session_token
from app.core.logger import get_logger
from app.services.mailer import ResendMailer
from app.services.mailer import DryRunMailer

logger = get_logger(__name__)


class MailService:
    def __init__(self):
        # Choose provider: Resend when configured, otherwise use DryRunMailer to
        # persist outgoing emails to disk for local development.
        if os.getenv("RESEND_API_KEY"):
            self.mailer = ResendMailer()
        else:
            self.mailer = DryRunMailer()
        self.frontend_base = os.getenv("FRONTEND_BASE_URL", "http://16.192.3.43")

    def send_invite(self, email: str, session_name: str) -> dict:
        # Build token/link
        expires = timedelta(days=1)
        session_token = create_session_token(email=email, session_name=session_name, expires_delta=expires)
        frontend = self.frontend_base.rstrip("/")
        invite_link = f"{frontend}/sign-up?session_token={session_token}"

        # Simple inline HTML template. Keep minimal to avoid external template dependency.
        html = f"""
        <html>
          <body>
            <p>Bonjour,</p>
            <p>Cliquez ici pour configurer votre compte: <a href=\"{invite_link}\">Activer mon compte</a></p>
            <p>Si vous n'avez pas demandé cette invitation, ignorez ce message.</p>
          </body>
        </html>
        """

        try:
            resp = self.mailer.send_email(to=email, subject="Invitation à rejoindre notre plateforme", html=html)
        except Exception as e:
            logger.error(f"[MAIL] Resend send failed: {e}")
            raise HTTPException(status_code=500, detail="Error sending invite email")

        return {"message": "Invitation envoyée avec succès", "resend_response": resp}
