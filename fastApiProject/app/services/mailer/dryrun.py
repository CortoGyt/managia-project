import datetime
import json
import logging
import os
import re
import uuid
from typing import Any

logger = logging.getLogger(__name__)

# M5 : les liens d'activation/réinitialisation embarqués dans le HTML contiennent
# un session_token en clair (ex: /sign-up?session_token=<jwt>). Ce fichier n'est
# qu'un artefact de debug local ; on le garde pour l'inspection visuelle du rendu,
# mais le token ne doit jamais finir en clair sur disque.
_SESSION_TOKEN_RE = re.compile(r"session_token=[^\"'\s&]+")


class DryRunMailer:
    """Écrit les emails sortants sur disque pour le développement local quand aucun fournisseur n'est configuré.

    Renvoie un dict avec le chemin du fichier, pour que les appelants puissent inspecter ce qui aurait été envoyé.
    Le session_token présent dans les liens d'activation/réinitialisation est caviardé avant écriture.
    """

    OUT_DIR = os.getenv("MAIL_DRYRUN_DIR", "logs/mail_dry_run")

    def __init__(self, default_from: str | None = None):
        self.default_from = default_from or os.getenv("MAILGUN_FROM", os.getenv("RESEND_FROM", "no-reply@example.local"))
        os.makedirs(self.OUT_DIR, exist_ok=True)

    def send_email(self, to: str, subject: str, html: str, from_addr: str | None = None, timeout: int = 10) -> dict[str, Any]:
        meta = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
            "to": to,
            "from": from_addr or self.default_from,
            "subject": subject,
        }

        filename = f"email-{meta['timestamp'].replace(':', '-')}-{meta['id']}.html"
        path = os.path.join(self.OUT_DIR, filename)
        redacted_html = _SESSION_TOKEN_RE.sub("session_token=***REDACTED***", html)

        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("<!--\n")
                f.write(json.dumps(meta, indent=2))
                f.write("\n-->\n")
                f.write(redacted_html)
        except (OSError, FileNotFoundError, PermissionError) as e:
            logger.error(f"[DryRunMailer] échec de l'écriture de l'email vers {path} : {e}")
            raise

        logger.info(f"[DryRunMailer] email écrit vers {path}")
        return {"dryrun_path": path, "meta": meta}
