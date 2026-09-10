#!/usr/bin/env python3
"""
Out-of-the-box generator for sign-up / password-reset link.

Run from `fastApiProject` directory:
  source ../.mangiavenv/bin/activate
  python scripts/generate_signup_link.py user@example.com [days]
    python scripts/generate_signup_link.py --email user@example.com --env dev

The script ensures the local `fastApiProject` package is importable and
prints a single URL containing a signed session token valid for `days`.
"""
import argparse
import os
import sys
from datetime import timedelta

# Ensure project root (fastApiProject) is on sys.path so `import app` works
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def _read_frontend_base_from_env_file(env_file_name: str):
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


def _read_env_value(env_file_name: str, key: str):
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
    from app.auth.oauth2 import create_session_token
except Exception as e:  # noqa: BLE001
    print("Failed to import application modules. Make sure you're running this from the fastApiProject directory and that dependencies are installed.")
    print("Error:", e)
    sys.exit(2)


def main():
    parser = argparse.ArgumentParser(
        description="Generate a sign-up/password-reset link for a single user"
    )
    parser.add_argument(
        "email_positional",
        nargs="?",
        help="Target email (backward-compatible positional arg)",
    )
    parser.add_argument(
        "days_positional",
        nargs="?",
        type=int,
        help="Expiry in days (backward-compatible positional arg)",
    )
    parser.add_argument("--email", dest="email_flag", help="Target user email")
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help="Token expiry in days (default: 1)",
    )
    parser.add_argument(
        "--minutes",
        type=int,
        default=None,
        help="Token expiry in minutes (overrides --days if provided)",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="Frontend base URL. Defaults to FRONTEND_BASE_URL env var or http://16.192.3.43",
    )
    parser.add_argument(
        "--env",
        choices=["current", "dev", "prod"],
        default="current",
        help="Resolve frontend URL from current env var (default) or from .env.dev/.env.prod",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Shortcut for --env dev",
    )
    args = parser.parse_args()

    if args.local:
        args.env = "dev"

    email = args.email_flag or args.email_positional
    if not email:
        print("Usage: generate_signup_link.py <email> [days]")
        print("   or: generate_signup_link.py --email <email> [--days N | --minutes N]")
        sys.exit(1)

    if args.minutes is not None and args.minutes <= 0:
        print("minutes must be > 0")
        sys.exit(1)

    if args.days is not None and args.days <= 0:
        print("days must be > 0")
        sys.exit(1)

    if args.days_positional is not None and args.days_positional <= 0:
        print("days must be > 0")
        sys.exit(1)

    days = args.days
    if days is None:
        days = args.days_positional if args.days_positional is not None else 1

    expires_delta = timedelta(minutes=args.minutes) if args.minutes is not None else timedelta(days=days)

    try:
        token = create_session_token(email=email, session_name="password_reset", expires_delta=expires_delta)
    except Exception as e:  # noqa: BLE001
        print("Failed to create session token:", e)
        sys.exit(3)

    if args.base_url:
        frontend_base = args.base_url
    elif args.env == "dev":
        frontend_base = _read_frontend_base_from_env_file(".env.dev") or "http://localhost:3000"
    elif args.env == "prod":
        frontend_base = _read_frontend_base_from_env_file(".env.prod") or "http://16.192.3.43"
    else:
        frontend_base = os.getenv("FRONTEND_BASE_URL")
        if not frontend_base:
            current_app_env = os.getenv("APP_ENV") or _read_env_value(".env", "APP_ENV") or ""
            current_app_env = current_app_env.lower()
            if current_app_env == "dev":
                frontend_base = _read_frontend_base_from_env_file(".env.dev") or "http://localhost:3000"
            elif current_app_env == "prod":
                frontend_base = _read_frontend_base_from_env_file(".env.prod") or "http://16.192.3.43"
            else:
                frontend_base = "http://16.192.3.43"

    frontend_base = frontend_base.rstrip('/')
    link = f"{frontend_base}/sign-up?session_token={token}"
    print(link)


if __name__ == "__main__":
    main()
