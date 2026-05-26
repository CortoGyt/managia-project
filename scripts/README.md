`scripts/generate_signup_links.py` — generate signup links with session tokens

Quick usage:

```
python scripts/generate_signup_links.py users.csv --out links.csv --base-url "http://localhost:8002/sign-up?session_token=" --expiry-minutes 1440 --yes
```

CSV must include `email` column. Output columns: `email`, `session_token`, `link`.

Security: tokens are JWT signed with app secret. Use only in dev or internal tooling. Replace with mail service for production.
