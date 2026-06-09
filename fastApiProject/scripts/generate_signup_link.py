#!/usr/bin/env python3
"""
Out-of-the-box generator for sign-up / password-reset link.

Run from `fastApiProject` directory:
  source ../.mangiavenv/bin/activate
  python scripts/generate_signup_link.py user@example.com [days]

The script ensures the local `fastApiProject` package is importable and
prints a single URL containing a signed session token valid for `days`.
"""
import os
import sys
from datetime import timedelta

# Ensure project root (fastApiProject) is on sys.path so `import app` works
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

try:
    from app.auth.oauth2 import create_session_token
except Exception as e:
    print("Failed to import application modules. Make sure you're running this from the fastApiProject directory and that dependencies are installed.")
    print("Error:", e)
    sys.exit(2)


def main():
    if len(sys.argv) < 2:
        print("Usage: generate_signup_link.py email [days]")
        sys.exit(1)
    email = sys.argv[1]
    try:
        days = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    except ValueError:
        print("days must be an integer")
        sys.exit(1)

    try:
        token = create_session_token(email=email, session_name="password_reset", expires_delta=timedelta(days=days))
    except Exception as e:
        print("Failed to create session token:", e)
        sys.exit(3)

    frontend_base = os.getenv("FRONTEND_BASE_URL", "http://16.192.3.43").rstrip('/')
    link = f"{frontend_base}/sign-up?session_token={token}"
    print(link)


if __name__ == "__main__":
    main()
