import os
import pytest
import requests


@pytest.mark.integration
def test_send_email_integration(test_email):
    api_key = os.getenv("MAILGUN_API_KEY") or os.getenv("MAILGUN_SENDING_API_KEY")
    domain = os.getenv("MAILGUN_DOMAIN") or "ai-explorer.tech"
    if not api_key:
        pytest.skip("MAILGUN_API_KEY not set")

    from_addr = os.getenv("MAILGUN_FROM", f"postmaster@{domain}")
    html = "<html><body><p>managia integration test email</p></body></html>"

    url = f"https://api.eu.mailgun.net/v3/{domain}/messages"
    payload = {"from": from_addr, "to": test_email, "subject": "managia integration test", "html": html}

    resp = requests.post(url, auth=("api", api_key), data=payload, timeout=20)

    assert resp.status_code in (200, 201, 202), f"Bad status {resp.status_code}: {resp.text}"

    # best-effort inspect response
    try:
        data = resp.json()
    except ValueError:
        pytest.skip("Response not JSON; check Mailgun status and logs")

    # Mailgun returns message or id; ensure request accepted
    assert ("id" in data) or ("message" in data) or (test_email in resp.text), "Unexpected response payload"
