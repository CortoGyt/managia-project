import os

import pytest


@pytest.mark.integration
def test_send_email_integration(test_email):
    """Integration test for sending email via AWS SES.

    Requires AWS credentials (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`).
    If not present, the test is skipped.
    """
    ses_key = os.getenv("AWS_ACCESS_KEY_ID")
    ses_secret = os.getenv("AWS_SECRET_ACCESS_KEY")
    ses_region = os.getenv("AWS_REGION")

    if not (ses_key and ses_secret and ses_region):
        pytest.skip("SES credentials not configured")

    html = "<html><body><p>managia integration test email</p></body></html>"

    try:
        import boto3
        from botocore.exceptions import ClientError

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
        pytest.fail(f"SES send failed: {e}")

    assert "MessageId" in resp
