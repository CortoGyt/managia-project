import os


def test_mailservice_send_invite(monkeypatch):
    # Ensure RESEND_API_KEY present to avoid fast-fail
    monkeypatch.setenv("RESEND_API_KEY", "testkey")

    called = {}

    def fake_send(self, to, subject, html, from_addr=None, timeout=10):
        called["to"] = to
        called["subject"] = subject
        called["html"] = html
        return {"id": "fake-resend-id"}

    monkeypatch.setattr("app.services.mailer.resend.ResendMailer.send_email", fake_send)

    from app.services.mail_service import MailService

    svc = MailService()
    res = svc.send_invite("user@example.com", "TestSession")

    assert "resend_response" in res
    assert called.get("to") == "user@example.com"
    assert "sign-up?session_token=" in called.get("html", "")


def test_userservice_password_reset_calls_resend(monkeypatch):
    monkeypatch.setenv("RESEND_API_KEY", "testkey")

    called = {}

    def fake_send(self, to, subject, html, from_addr=None, timeout=10):
        called["to"] = to
        called["subject"] = subject
        called["html"] = html
        return {"id": "fake-resend-id"}

    monkeypatch.setattr("app.services.mailer.resend.ResendMailer.send_email", fake_send)

    from app.services.user_service import UserService

    svc = UserService()
    svc._send_password_reset_email("resetme@example.com")

    assert called.get("to") == "resetme@example.com"
    assert "sign-up?session_token=" in called.get("html", "")
