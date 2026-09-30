#!/usr/bin/env python3
"""
Script simple de test d'envoi SES pour le développement.

Utilisation :
  pip install boto3
  export AWS_ACCESS_KEY_ID=...
  export AWS_SECRET_ACCESS_KEY=...
  export AWS_REGION=eu-west-1
  export SES_FROM_EMAIL=verified-sender@example.com
  export SES_TO_EMAIL=verified-recipient@example.com
  python scripts/test_ses_send.py

Notes :
  - En sandbox SES, l'expéditeur et le destinataire doivent tous deux être vérifiés.
  - En production (hors sandbox), seule l'identité de l'expéditeur doit être vérifiée.
"""
import os
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

# Tente de charger automatiquement le .env depuis fastApiProject/.env quand python-dotenv est disponible
try:
    from dotenv import load_dotenv  # type: ignore
except Exception:  # noqa: BLE001
    load_dotenv = None

# Charge automatiquement le .env dans repo/fastApiProject/.env, par confort en dev
env_path = Path(__file__).resolve().parents[1] / "fastApiProject" / ".env"
if load_dotenv:
    load_dotenv(dotenv_path=str(env_path))
else:
    if env_path.exists():
        print(
            f".env trouvé à {env_path} mais python-dotenv n'est pas installé."
            " Installez-le avec : pip install python-dotenv, ou exportez les variables d'environnement manuellement."
        )


def get_env(name: str) -> str:
    var = os.getenv(name)
    if not var:
        print(f"Variable d'environnement manquante : {name}")
        sys.exit(1)
    return var


def send_test_email():
    region = get_env("AWS_REGION")
    sender = get_env("SES_FROM_EMAIL")
    recipient = get_env("SES_TO_EMAIL")

    subject = "SES dev test"
    body_text = "SES dev test - plaintext"
    body_html = "<html><body><h1>SES dev test</h1><p>This is a test email sent using AWS SES via boto3.</p></body></html>"

    client = boto3.client("ses", region_name=region)

    try:
        resp = client.send_email(
            Source=sender,
            Destination={"ToAddresses": [recipient]},
            Message={
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {
                    "Text": {"Data": body_text, "Charset": "UTF-8"},
                    "Html": {"Data": body_html, "Charset": "UTF-8"},
                },
            },
        )
    except ClientError as e:
        print("Échec de l'envoi :", e.response.get("Error", {}).get("Message"))
        sys.exit(2)

    print("MessageId :", resp.get("MessageId"))


if __name__ == "__main__":
    send_test_email()
