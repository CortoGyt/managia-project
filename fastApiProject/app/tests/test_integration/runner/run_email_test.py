#!/usr/bin/env python3
"""Lanceur de test email tout-en-un pour les tests d'intégration.

- Charge l'environnement depuis `fastApiProject/.env` s'il existe.
- Définit `TEST_EMAIL` sur l'adresse cible (codée en dur).
- Exécute pytest pour le test d'intégration mail.

Aucun argument requis.
"""
import os
import shlex
import subprocess
import sys

ROOT_ENV = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", ".env"))
TARGET_EMAIL = "gayetcorto909@gmail.com"


def load_env_file(path: str):
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # prend en charge KEY=VALUE et KEY="VALUE"
            if "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if val.startswith('"') and val.endswith('"'):
                val = val[1:-1]
            if val.startswith("'") and val.endswith("'"):
                val = val[1:-1]
            os.environ.setdefault(key, val)


if __name__ == "__main__":
    print("Chargement de l'environnement :", ROOT_ENV)
    load_env_file(ROOT_ENV)
    # définit l'email de test
    os.environ["TEST_EMAIL"] = TARGET_EMAIL

    if not (os.environ.get("MAILGUN_API_KEY") or os.environ.get("MAILGUN_SENDING_API_KEY")):
        print("ERREUR : clés API MAILGUN non définies dans l'environnement. Abandon.")
        sys.exit(2)

    # exécute pytest pour le test spécifique (désormais dans le dossier test_integration)
    cmd = [sys.executable, "-m", "pytest", "app/tests/test_integration/test_send_email_integration.py::test_send_email_integration", "-q", "-s"]
    print("Exécution :", " ".join(shlex.quote(c) for c in cmd))
    ret = subprocess.run(cmd, check=False)
    sys.exit(ret.returncode)
