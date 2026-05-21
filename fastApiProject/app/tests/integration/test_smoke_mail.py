import os
import pytest
import json
from pathlib import Path

# Dry-run only (writes to logs/mail_dry_run/):
# pytest -q test_smoke_mail.py --run-smoke-mail
# Dry-run + real send (will use RESEND_API_KEY from your .env):
# pytest -q test_smoke_mail.py --run-smoke-mail --run-smoke-mail-real

def load_env_file(path: Path):
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip()
        if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
            v = v[1:-1]
        os.environ.setdefault(k, v)


def test_smoke_mail_write_and_optional_real_send(request):
    if not request.config.getoption("--run-smoke-mail"):
        pytest.skip("Use --run-smoke-mail to run smoke mail tests")
    # Load fastApiProject/.env if present so developer settings are picked up
    repo_root = Path(__file__).resolve().parents[3]
    env_path = repo_root / ".env"
    load_env_file(env_path)

    target_email = os.environ.get("SUPERADMIN_EMAIL", "corto.gayetun@gmail.com")

    # Save and remove RESEND_API_KEY for dry-run phase
    orig_resend = os.environ.pop("RESEND_API_KEY", None)

    from app.services.mail_service import MailService
    from app.services.user_service import UserService

    # Dry-run phase: ensure mails written to disk
    ms = MailService()
    us = UserService()

    resp = ms.send_invite(target_email, "SmokeTestSession")
    assert isinstance(resp, dict)
    rr = resp.get("resend_response")
    assert rr is not None, "expected resend_response in invite result"
    # Dry-run response should contain `dryrun_path`
    assert "dryrun_path" in rr, f"dryrun_path missing in {rr}"
    path = Path(rr["dryrun_path"])
    assert path.exists(), f"dryrun file {path} not found"
    content = path.read_text(encoding="utf-8")
    assert target_email in content

    # Password reset should also write a file
    us._send_password_reset_email(target_email)
    # Find newest file in logs/mail_dry_run
    out_dir = Path(os.getenv("MAIL_DRYRUN_DIR", "logs/mail_dry_run"))
    files = sorted(out_dir.glob("*.html"), key=lambda p: p.stat().st_mtime)
    assert files, "no dry-run mail files found"
    latest = files[-1]
    latest_content = latest.read_text(encoding="utf-8")
    assert target_email in latest_content

    # Restore RESEND_API_KEY and optionally perform a real send if explicitly allowed
    if orig_resend:
        os.environ["RESEND_API_KEY"] = orig_resend

    if request.config.getoption("--run-smoke-mail-real"):
        ms_real = MailService()
        us_real = UserService()
        real_resp = ms_real.send_invite(target_email, "SmokeTestSessionReal")
        assert isinstance(real_resp, dict)
        # Resend API typically returns an object; presence of keys is considered success
        assert real_resp, "empty response from real send"
        us_real._send_password_reset_email(target_email)
