import json
import os
from datetime import timedelta

import requests
from app.services.mailer.dryrun import DryRunMailer
from fastapi import HTTPException

from app.auth.oauth2 import create_session_token
from app.core.logger import get_logger

logger = get_logger(__name__)

_DOMAIN = "mail.ai-explorer.tech"


class MailService:
    def __init__(self):
        self.api_key = os.environ.get("MAILGUN_API_KEY")
        self.domain = _DOMAIN

    def send_invite(self, email: str, session_name: str) -> dict:
        # If Mailgun not configured, perform a dry-run using DryRunMailer so
        # tests and local development still produce the expected files.
        if not self.api_key:
            dry = DryRunMailer()
            expires = timedelta(days=1)
            session_token = create_session_token(email=email, session_name=session_name, expires_delta=expires)
            invite_link = f"https://ai-explorer.tech/sign-up?session_token={session_token}"
            html = f"<p>Invitation: {invite_link}</p>"
            rr = dry.send_email(to=email, subject="Invitation à rejoindre notre plateforme", html=html)
            # Return neutral key name `mail_response` (replaces old `resend_response`) and keep
            # backward-compatible `message` key expected by unit tests.
            return {"mail_response": rr, "message": "Invitation envoyée avec succès"}

        expires = timedelta(days=1)
        session_token = create_session_token(email=email, session_name=session_name, expires_delta=expires)
        invite_link = f"https://ai-explorer.tech/sign-up?session_token={session_token}"

        try:
            response = requests.post(
                f"https://api.eu.mailgun.net/v3/{self.domain}/messages",
                auth=("api", self.api_key),
                data={
                    "from": f"Ai Explorer's team <postmaster@{self.domain}>",
                    "to": email,
                    "subject": "Invitation à rejoindre notre plateforme",
                    "template": "invitation template",
                    "h:X-Mailgun-Variables": json.dumps({
                        "invite_link": invite_link,
                        "session_name": session_name,
                        "email": email,
                    }),
                },
            )
        except requests.exceptions.RequestException as e:
            logger.error(f"[MAIL] Mailgun request failed: {e}")
            raise HTTPException(status_code=500, detail="Error communicating with Mailgun")

        if response.status_code != 200:
            logger.error(f"[MAIL] Mailgun returned {response.status_code}: {response.text}")
            raise HTTPException(status_code=response.status_code, detail=f"Mailgun error: {response.text}")

        return {"message": "Invitation envoyée avec succès"}
