import os
import json
import datetime
import uuid
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class DryRunMailer:
    """Writes outgoing emails to disk for local development when no provider is configured.

    Returns a dict with the file path so callers can inspect what would have been sent.
    """

    OUT_DIR = os.getenv("MAIL_DRYRUN_DIR", "logs/mail_dry_run")

    def __init__(self, default_from: Optional[str] = None):
        self.default_from = default_from or os.getenv("MAILGUN_FROM", os.getenv("RESEND_FROM", "no-reply@example.local"))
        os.makedirs(self.OUT_DIR, exist_ok=True)

    def send_email(self, to: str, subject: str, html: str, from_addr: Optional[str] = None, timeout: int = 10) -> Dict[str, Any]:
        meta = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
            "to": to,
            "from": from_addr or self.default_from,
            "subject": subject,
        }

        filename = f"email-{meta['timestamp'].replace(':', '-')}-{meta['id']}.html"
        path = os.path.join(self.OUT_DIR, filename)

        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("<!--\n")
                f.write(json.dumps(meta, indent=2))
                f.write("\n-->\n")
                f.write(html)
        except (OSError, IOError, FileNotFoundError, PermissionError) as e:
            logger.error(f"[DryRunMailer] failed to write email to {path}: {e}")
            raise

        logger.info(f"[DryRunMailer] wrote email to {path}")
        return {"dryrun_path": path, "meta": meta}
