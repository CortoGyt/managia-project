#!/usr/bin/env python3
"""All-in-one email test runner for integration tests.

- Loads environment from project `app/.env` if present.
- Sets `TEST_EMAIL` to target address (hardcoded).
- Runs pytest for the mail integration test.

No args required.
"""
import os
import sys
import shlex
import subprocess

# runner moved deeper; root .env is three levels up from this file
ROOT_ENV = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env"))
TARGET_EMAIL = "gayetcorto909@gmail.com"


def load_env_file(path: str):
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # support KEY=VALUE and KEY="VALUE"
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
    print("Load env:", ROOT_ENV)
    load_env_file(ROOT_ENV)
    # set test email
    os.environ["TEST_EMAIL"] = TARGET_EMAIL

    if not (os.environ.get("MAILGUN_API_KEY") or os.environ.get("MAILGUN_SENDING_API_KEY")):
        print("ERROR: MAILGUN API keys not set in environment. Aborting.")
        sys.exit(2)

    # run pytest for specific test (now in test_integration folder)
    cmd = [sys.executable, "-m", "pytest", "app/tests/test_integration/test_send_email_integration.py::test_send_email_integration", "-q", "-s"]
    print("Running:", " ".join(shlex.quote(c) for c in cmd))
    ret = subprocess.run(cmd)
    sys.exit(ret.returncode)
#!/usr/bin/env python3
"""All-in-one email test runner for integration tests.

- Loads environment from `fastApiProject/.env` if present.
- Sets `TEST_EMAIL` to target address (hardcoded).
- Runs pytest for the mail integration test.

No args required.
"""
import os
import sys
import shlex
import subprocess

ROOT_ENV = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
TARGET_EMAIL = "gayetcorto909@gmail.com"


def load_env_file(path: str):
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # support KEY=VALUE and KEY="VALUE"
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
    print("Load env:", ROOT_ENV)
    load_env_file(ROOT_ENV)
    # set test email
    os.environ["TEST_EMAIL"] = TARGET_EMAIL

    if not (os.environ.get("MAILGUN_API_KEY") or os.environ.get("MAILGUN_SENDING_API_KEY")):
        print("ERROR: MAILGUN API keys not set in environment. Aborting.")
        sys.exit(2)

    # run pytest for specific test (now in test_integration folder)
    cmd = [sys.executable, "-m", "pytest", "app/tests/test_integration/test_send_email_integration.py::test_send_email_integration", "-q", "-s"]
    print("Running:", " ".join(shlex.quote(c) for c in cmd))
    ret = subprocess.run(cmd)
    sys.exit(ret.returncode)
