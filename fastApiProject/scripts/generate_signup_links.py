#!/usr/bin/env python3
"""
Generate signup links with session tokens from CSV file.

Run from `fastApiProject` directory so `app` package imports work:
  source ../.mangiavenv/bin/activate
  python scripts/generate_signup_links.py users.csv --out links.csv

CSV must contain column named `email` (case-insensitive).
"""
import argparse
import csv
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
    print("Failed import create_session_token:", e, file=sys.stderr)
    sys.exit(1)


def generate_links(csv_path, out_path, base_url, session_name, expiry_minutes):
    rows_out = []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader, start=1):
            email = None
            for k in ("email", "Email", "EMAIL"):
                if k in row and row[k].strip():
                    email = row[k].strip()
                    break
            if not email:
                print(f"Skipping row {i}: no email column/empty value", file=sys.stderr)
                continue

            token = create_session_token(email=email, session_name=session_name, expires_delta=timedelta(minutes=expiry_minutes))
            link = base_url + token
            rows_out.append({"email": email, "session_token": token, "link": link})

    # write output csv
    with open(out_path, "w", newline="", encoding="utf-8") as outfh:
        fieldnames = ["email", "session_token", "link"]
        writer = csv.DictWriter(outfh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows_out)

    return rows_out


def main():
    p = argparse.ArgumentParser(description="Generate signup links with session tokens from CSV")
    p.add_argument("csv", help="Input CSV path (must contain email column)")
    p.add_argument("--out", default="signup_links.csv", help="Output CSV path")
    p.add_argument("--base-url", default="http://localhost:8002/sign-up?session_token=", help="Base signup URL prefix (append token)")
    p.add_argument("--session-name", default="invite", help="Session name to encode in token")
    p.add_argument("--expiry-minutes", type=int, default=60*24, help="Token expiry in minutes (default 24h)")
    p.add_argument("--yes", action="store_true", help="Skip confirmation prompt")
    args = p.parse_args()

    if not args.yes:
        resp = input(f"Generate tokens for users in {args.csv}? This will create session tokens. Type 'yes' to continue: ")
        if resp.strip().lower() != "yes":
            print("Aborted.")
            sys.exit(1)

    if not os.path.exists(args.csv):
        print("Input CSV not found:", args.csv, file=sys.stderr)
        sys.exit(1)

    print("Generating links...")
    out = generate_links(args.csv, args.out, args.base_url, args.session_name, args.expiry_minutes)
    print(f"Wrote {len(out)} links to {args.out}")


if __name__ == "__main__":
    main()
