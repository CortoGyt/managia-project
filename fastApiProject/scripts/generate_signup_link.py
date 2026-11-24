#!/usr/bin/env python3
"""
generateur "Out-of-the-box" pour le lien d'inscription / réinitialisation de mot de passe.

Exécuter depuis le répertoire `fastApiProject`:
  source ../.mangiavenv/bin/activate
  python scripts/generate_signup_link.py user@example.com [days]
    python scripts/generate_signup_link.py --email user@example.com --env dev

Ce script garantit que le package local `fastApiProject` est importable et
affiche une URL unique contenant un jeton de session signé valide pendant `days`.
"""
import argparse
import os
import sys
from datetime import timedelta

# Assure que le répertoire racine du projet (fastApiProject) est dans sys.path pour que `import app` fonctionne
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def _lire_base_frontend_depuis_fichier_env(env_file_name: str):
    env_path = os.path.join(PROJECT_ROOT, env_file_name)
    if not os.path.exists(env_path):
        return None

    try:
        with open(env_path, "r", encoding="utf-8") as file_handle:
            for raw_line in file_handle:
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("FRONTEND_BASE_URL="):
                    value = line.split("=", 1)[1].strip().strip('"').strip("'")
                    return value or None
    except OSError:
        return None

    return None


def _lire_valeur_env(env_file_name: str, key: str):
    env_path = os.path.join(PROJECT_ROOT, env_file_name)
    if not os.path.exists(env_path):
        return None

    try:
        with open(env_path, "r", encoding="utf-8") as file_handle:
            for raw_line in file_handle:
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith(f"{key}="):
                    value = line.split("=", 1)[1].strip().strip('"').strip("'")
                    return value or None
    except OSError:
        return None

    return None

try:
    from app.auth.oauth2 import creer_token_session
except Exception as e:  # noqa: BLE001
    print("Erreur lors de l'importation des modules de l'application. Assurez-vous d'exécuter ce script depuis le répertoire fastApiProject et que les dépendances sont installées.")
    print("Erreur:", e)
    sys.exit(2)


def main():
    parser = argparse.ArgumentParser(
        description="Génère un lien d'inscription / réinitialisation de mot de passe pour un seul utilisateur"
    )
    parser.add_argument(
        "email_positional",
        nargs="?",
        help="email cible (argument positionnel rétro-compatible)",
    )
    parser.add_argument(
        "days_positional",
        nargs="?",
        type=int,
        help="Durée de validité en jours (argument positionnel rétro-compatible)",
    )
    parser.add_argument("--email", dest="email_flag", help="Email de l'utilisateur cible")
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help="Durée de validité du jeton en jours (par défaut : 1)",
    )
    parser.add_argument(
        "--minutes",
        type=int,
        default=None,
        help="Durée de validité du jeton en minutes (remplace --days si fourni)",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="URL de base du frontend. Par défaut : variable d'environnement FRONTEND_BASE_URL ou http://16.192.3.43",
    )
    parser.add_argument(
        "--env",
        choices=["current", "dev", "prod"],
        default="current",
        help="Résout l'URL du frontend à partir de la variable d'environnement actuelle (par défaut) ou à partir de .env.dev/.env.prod",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Raccourci pour --env dev",
    )
    args = parser.parse_args()

    if args.local:
        args.env = "dev"

    email = args.email_flag or args.email_positional
    if not email:
        print("Utilisation: generate_signup_link.py <email> [days]")
        print("   ou: generate_signup_link.py --email <email> [--days N | --minutes N]")
        sys.exit(1)

    if args.minutes is not None and args.minutes <= 0:
        print("minutes doit être > 0")
        sys.exit(1)

    if args.days is not None and args.days <= 0:
        print("jours doit être > 0")
        sys.exit(1)

    if args.days_positional is not None and args.days_positional <= 0:
        print("jours doit être > 0")
        sys.exit(1)

    days = args.days
    if days is None:
        days = args.days_positional if args.days_positional is not None else 1

    expires_delta = timedelta(minutes=args.minutes) if args.minutes is not None else timedelta(days=days)

    try:
        token = creer_token_session(email=email, session_name="password_reset", expires_delta=expires_delta)
    except Exception as e:  # noqa: BLE001
        print("erreur lors de la création du jeton de session :", e)
        sys.exit(3)

    if args.base_url:
        frontend_base = args.base_url
    elif args.env == "dev":
        frontend_base = _lire_base_frontend_depuis_fichier_env(".env.dev") or "http://localhost:3000"
    elif args.env == "prod":
        frontend_base = _lire_base_frontend_depuis_fichier_env(".env.prod") or "http://16.192.3.43"
    else:
        frontend_base = os.getenv("FRONTEND_BASE_URL")
        if not frontend_base:
            current_app_env = os.getenv("APP_ENV") or _lire_valeur_env(".env", "APP_ENV") or ""
            current_app_env = current_app_env.lower()
            if current_app_env == "dev":
                frontend_base = _lire_base_frontend_depuis_fichier_env(".env.dev") or "http://localhost:3000"
            elif current_app_env == "prod":
                frontend_base = _lire_base_frontend_depuis_fichier_env(".env.prod") or "http://16.192.3.43"
            else:
                frontend_base = "http://16.192.3.43"

    frontend_base = frontend_base.rstrip('/')
    link = f"{frontend_base}/sign-up?session_token={token}"
    print(link)


if __name__ == "__main__":
    main()
