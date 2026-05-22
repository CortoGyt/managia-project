import os


def test_mailservice_send_invite(monkeypatch):
    # Ensure MAILGUN_API_KEY present to avoid fast-fail
    monkeypatch.setenv("MAILGUN_API_KEY", "testkey")

    called = {}

    def fake_post(url, auth=None, data=None, **kwargs):
        called["to"] = data.get("to")
        called["subject"] = data.get("subject")
        vars_json = data.get("h:X-Mailgun-Variables")
        try:
            import json as _json

            vars = _json.loads(vars_json or "{}")
        except Exception:
            vars = {}
        called["invite_link"] = vars.get("invite_link")

        class FakeResp:
            status_code = 200

            text = "OK"

        return FakeResp()

    monkeypatch.setattr("requests.post", fake_post)

    from app.services.mail_service import MailService

    svc = MailService()
    res = svc.send_invite("user@example.com", "TestSession")

    assert isinstance(res, dict)
    assert res.get("message") == "Invitation envoyée avec succès"
    assert called.get("to") == "user@example.com"
    assert "sign-up?session_token=" in (called.get("invite_link") or "")


def test_userservice_password_reset_calls_resend(monkeypatch):
    monkeypatch.setenv("MAILGUN_API_KEY", "testkey")

    called = {}

    def fake_post(url, auth=None, data=None, **kwargs):
        called["to"] = data.get("to")
        # capture raw html when present (MailgunMailer uses `html` field)
        called["html"] = data.get("html")
        vars_json = data.get("h:X-Mailgun-Variables")
        try:
            import json as _json

            vars = _json.loads(vars_json or "{}")
        except Exception:
            vars = {}
        called["invite_link"] = vars.get("invite_link")

        class FakeResp:
            status_code = 200

            text = "OK"

            def json(self):
                return {"id": "fake-id"}

        return FakeResp()

    monkeypatch.setattr("requests.post", fake_post)

    from app.services.user_service import UserService

    svc = UserService()
    svc._send_password_reset_email("resetme@example.com")

    assert called.get("to") == "resetme@example.com"
    assert "sign-up?session_token=" in (called.get("invite_link") or called.get("html") or "")
