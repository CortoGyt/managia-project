import logging
import os
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)


class SESMailer:
    """Enveloppe simple autour du client boto3 SES, exposant `send_email(to, subject, html, from_addr)`.

    Volontairement minimal : renvoie le dict de réponse boto3 en cas de succès
    et lève une exception en cas d'erreur.
    """

    def __init__(self, region: str | None = None, source: str | None = None):
        self.region = region or os.getenv("AWS_REGION")
        self.source = source or os.getenv("SES_FROM_EMAIL") or f"no-reply@{os.getenv('MAIL_HOST_IP','127.0.0.1')}"
        self.client = boto3.client("ses", region_name=self.region)

    def send_email(self, to: str, subject: str, html: str, from_addr: str | None = None, timeout: int = 10) -> dict[str, Any]:
        source = from_addr or self.source
        try:
            resp = self.client.send_email(
                Source=source,
                Destination={"ToAddresses": [to]},
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": {"Html": {"Data": html, "Charset": "UTF-8"}},
                },
            )
            return resp
        except (BotoCoreError, ClientError) as e:
            logger.error(f"[SESMailer] Échec de l'envoi : {e}")
            raise
