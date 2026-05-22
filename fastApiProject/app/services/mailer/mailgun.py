import os
import json
import logging
from typing import Optional, Dict, Any

import requests

logger = logging.getLogger(__name__)


class MailgunMailer:
    """Minimal Mailgun wrapper exposing `send_email(to, subject, html, from_addr)`.

    Uses `MAILGUN_SENDING_API_KEY` or `MAILGUN_API_KEY` and `MAILGUN_DOMAIN`.
    Returns Mailgun response JSON when available.
    """

    API_BASE = os.getenv("MAILGUN_API_BASE", "https://api.eu.mailgun.net")

    def __init__(self, api_key: Optional[str] = None, domain: Optional[str] = None, default_from: Optional[str] = None):
        self.api_key = api_key or os.getenv("MAILGUN_SENDING_API_KEY") or os.getenv("MAILGUN_API_KEY")
        self.domain = domain or os.getenv("MAILGUN_DOMAIN") or "ai-explorer.tech"
        self.default_from = default_from or os.getenv("MAILGUN_FROM", f"postmaster@{self.domain}")

    def send_email(self, to: str, subject: str, html: str, from_addr: Optional[str] = None, timeout: int = 10) -> Dict[str, Any]:
        if not self.api_key:
            logger.error("Mailgun API key not configured (MAILGUN_SENDING_API_KEY or MAILGUN_API_KEY)")
            raise RuntimeError("MAILGUN_API_KEY not set")

        url = f"{self.API_BASE}/v3/{self.domain}/messages"
        payload = {
            "from": from_addr or self.default_from,
            "to": to,
            "subject": subject,
            "html": html,
        }

        try:
            resp = requests.post(url, auth=("api", self.api_key), data=payload, timeout=timeout)
        except requests.exceptions.RequestException as e:
            logger.error(f"[MailgunMailer] request failed: {e}")
            raise

        if resp.status_code not in (200, 201, 202):
            logger.error(f"[MailgunMailer] unexpected status {resp.status_code}: {resp.text}")
            raise RuntimeError(f"Mailgun send failed: {resp.status_code}: {resp.text}")

        try:
            return resp.json()
        except ValueError:
            return {"status_code": resp.status_code, "text": resp.text}
