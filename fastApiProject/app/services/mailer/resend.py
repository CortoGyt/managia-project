import os
import json
import logging
from typing import Optional, Dict, Any

import requests

logger = logging.getLogger(__name__)


class ResendMailer:
    """Small wrapper around Resend REST API using `requests`.

    Usage:
        mailer = ResendMailer()
        mailer.send_email(to_addr, subject, html)
    """

    API_URL = "https://api.resend.com/emails"

    def __init__(self, api_key: Optional[str] = None, default_from: Optional[str] = None):
        self.api_key = api_key or os.getenv("RESEND_API_KEY")
        self.default_from = default_from or os.getenv("RESEND_FROM", "onboarding@resend.dev")

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def send_email(self, to: str, subject: str, html: str, from_addr: Optional[str] = None, timeout: int = 10) -> Dict[str, Any]:
        if not self.api_key:
            logger.error("Resend API key not configured (RESEND_API_KEY)")
            raise RuntimeError("RESEND_API_KEY not set")

        payload = {
            "from": from_addr or self.default_from,
            "to": to,
            "subject": subject,
            "html": html,
        }

        try:
            resp = requests.post(self.API_URL, headers=self._headers(), json=payload, timeout=timeout)
        except requests.exceptions.RequestException as e:
            logger.error(f"[ResendMailer] request failed: {e}")
            raise

        if resp.status_code not in (200, 201, 202):
            logger.error(f"[ResendMailer] unexpected status {resp.status_code}: {resp.text}")
            raise RuntimeError(f"Resend send failed: {resp.status_code}: {resp.text}")

        try:
            return resp.json()
        except ValueError:
            return {"status_code": resp.status_code, "text": resp.text}
