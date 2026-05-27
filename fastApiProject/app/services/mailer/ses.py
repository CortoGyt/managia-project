import os
from typing import Optional, Dict, Any

import logging

logger = logging.getLogger(__name__)


class SESMailer:
    """Simple wrapper around boto3 SES client exposing `send_email(to, subject, html, from_addr)`.

    This is intentionally minimal — it returns the boto3 response dict on success
    and raises on error.
    """

    def __init__(self, region: Optional[str] = None, source: Optional[str] = None):
        import boto3

        self.region = region or os.getenv("AWS_REGION")
        self.source = source or os.getenv("SES_FROM_EMAIL") or f"no-reply@{os.getenv('MAIL_HOST_IP','127.0.0.1')}"
        self.client = boto3.client("ses", region_name=self.region)

    def send_email(self, to: str, subject: str, html: str, from_addr: Optional[str] = None, timeout: int = 10) -> Dict[str, Any]:
        from botocore.exceptions import ClientError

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
        except ClientError as e:
            logger.error(f"[SESMailer] Send failed: {e}")
            raise
