import os


def test_mailservice_send_invite(monkeypatch):
    # Ensure no AWS creds so MailService falls back to DryRunMailer
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    monkeypatch.delenv("AWS_REGION", raising=False)

    called = {}

    def fake_send(self, to, subject, html, from_addr=None, timeout=10):
        called["to"] = to
        called["subject"] = subject
        # capture invite link from HTML
        called["html"] = html
        return {"dryrun_path": "/tmp/fake.html", "meta": {"to": to}}

    monkeypatch.setattr("fastApiProject.app.services.mailer.dryrun.DryRunMailer.send_email", fake_send)

    from fastApiProject.app.services.mail_service import MailService

    svc = MailService()
    res = svc.send_invite("user@example.com", "TestSession")

    assert isinstance(res, dict)
    assert res.get("message") == "Invitation envoyée avec succès"
    assert called.get("to") == "user@example.com"
    assert "sign-up?session_token=" in (called.get("html") or "")


def test_userservice_password_reset_calls_resend(monkeypatch):
    # Ensure no AWS creds so UserService uses DryRunMailer
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    monkeypatch.delenv("AWS_REGION", raising=False)

    called = {}

    def fake_send(self, to, subject, html, from_addr=None, timeout=10):
        called["to"] = to
        called["html"] = html
        return {"dryrun_path": "/tmp/fake.html", "meta": {"to": to}}

    monkeypatch.setattr("fastApiProject.app.services.mailer.dryrun.DryRunMailer.send_email", fake_send)

    from fastApiProject.app.services.user_service import UserService

    svc = UserService()
    svc._send_password_reset_email("resetme@example.com")

    assert called.get("to") == "resetme@example.com"
    assert "sign-up?session_token=" in called.get("html", "")
