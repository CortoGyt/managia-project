import os
from pathlib import Path

import pytest
from app.services.mail_service import MailService
from app.services.user_service import UserService

# Dry-run uniquement (écrit dans logs/mail_dry_run/) :
# pytest -q test_smoke_mail.py --run-smoke-mail
# Dry-run + envoi réel (utilisera les clés API Mailgun de votre .env) :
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
        pytest.skip("Utiliser --run-smoke-mail pour exécuter les tests de fumée sur les mails")
    # Charge fastApiProject/.env s'il existe, pour reprendre les réglages du développeur
    repo_root = Path(__file__).resolve().parents[3]
    env_path = repo_root / ".env"
    load_env_file(env_path)

    target_email = os.environ.get("SUPERADMIN_EMAIL", "corto.gayetun@gmail.com")

    # Pas de Mailgun dans le projet : n'exécute que la phase dry-run sauf si --run-smoke-mail-real

    # Phase dry-run : garantit que les mails sont bien écrits sur disque
    ms = MailService()
    us = UserService()

    resp = ms.send_invite(target_email, "SmokeTestSession")
    assert isinstance(resp, dict)
    rr = resp.get("mail_response")
    assert rr is not None, "mail_response attendu dans le résultat de l'invitation"
    # La réponse dry-run devrait contenir `dryrun_path`
    assert "dryrun_path" in rr, f"dryrun_path manquant dans {rr}"
    path = Path(rr["dryrun_path"])
    assert path.exists(), f"fichier dry-run {path} introuvable"
    content = path.read_text(encoding="utf-8")
    assert target_email in content

    # La réinitialisation de mot de passe devrait aussi écrire un fichier
    us._send_password_reset_email(target_email)
    # Recherche le fichier le plus récent dans logs/mail_dry_run
    out_dir = Path(os.getenv("MAIL_DRYRUN_DIR", "logs/mail_dry_run"))
    files = sorted(out_dir.glob("*.html"), key=lambda p: p.stat().st_mtime)
    assert files, "aucun fichier de mail dry-run trouvé"
    latest = files[-1]
    latest_content = latest.read_text(encoding="utf-8")
    assert target_email in latest_content

    # Effectue éventuellement un envoi réel si explicitement autorisé et si SES est configuré
    if request.config.getoption("--run-smoke-mail-real"):
        if os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY") and os.getenv("AWS_REGION"):
            ms_real = MailService()
            us_real = UserService()
            real_resp = ms_real.send_invite(target_email, "SmokeTestSessionReal")
            assert isinstance(real_resp, dict)
            assert real_resp, "réponse vide lors de l'envoi réel"
            us_real._send_password_reset_email(target_email)
        else:
            pytest.skip("SES non configuré pour un envoi réel")
