import os

import boto3
import pytest
from botocore.exceptions import ClientError


@pytest.mark.integration
def test_send_email_integration(test_email):
    """Test d'intégration pour l'envoi d'email via AWS SES.

    Nécessite des identifiants AWS (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`).
    S'ils sont absents, le test est ignoré.
    """
    ses_key = os.getenv("AWS_ACCESS_KEY_ID")
    ses_secret = os.getenv("AWS_SECRET_ACCESS_KEY")
    ses_region = os.getenv("AWS_REGION")

    if not (ses_key and ses_secret and ses_region):
        pytest.skip("Identifiants SES non configurés")

    html = "<html><body><p>managia integration test email</p></body></html>"

    try:

        client = boto3.client("ses", region_name=ses_region)
        resp = client.send_email(
            Source=os.getenv("SES_FROM_EMAIL", f"postmaster@{os.getenv('MAIL_HOST_IP','127.0.0.1')}"),
            Destination={"ToAddresses": [test_email]},
            Message={
                "Subject": {"Data": "managia integration test", "Charset": "UTF-8"},
                "Body": {"Html": {"Data": html, "Charset": "UTF-8"}},
            },
        )
    except ClientError as e:
        pytest.fail(f"Échec de l'envoi SES : {e}")

    assert "MessageId" in resp
