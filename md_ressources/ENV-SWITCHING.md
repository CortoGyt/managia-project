# Environment Switching Guide — Single-Point Control (APP_ENV)

## Overview

**Before:** Switching from dev to prod required editing multiple files (compose, .env, frontend .env.local).

**Now:** One variable `APP_ENV` in the `.env` file controls everything.

```bash
# Before (tedious):
# 1. Edit docker-compose selection
# 2. Edit fastApiProject/.env
# 3. Edit reactapp/.env.local
# 4. Edit nginx config
# 5. Hope everything aligns...

# After (simple):
./switch-env.sh dev    # or prod
```

---

## How It Works

### The Single Authority: `APP_ENV`

File: `fastApiProject/.env`
```
APP_ENV=dev    # or "prod"
```

This one variable auto-derives:
- Backend `HTTPS_ENABLED` (prod→true, dev→false)
- Cookie security flags (`COOKIE_SECURE`, `COOKIE_SAMESITE`)
- Allows `config.py` to know the current mode

### Environment Templates

Two templates exist in `fastApiProject/`:

- **`.env.dev`** — Development defaults (localhost, test credentials)
- **`.env.prod`** — Production template (production hosts, requires editing)

### The Switch Script

```bash
./switch-env.sh [dev|prod]
```

What it does:
1. Validates input (dev or prod)
2. Backs up current `.env` to `.env.backup.YYYYMMDD-HHMMSS`
3. Copies template to `.env`
4. Shows key settings applied
5. **For prod:** warns you to edit sensitive values

---

## Quick Start

### 1. Switch to Development

```bash
./switch-env.sh dev
```

Then **update sensitive values** in `fastApiProject/.env`:
```bash
nano fastApiProject/.env
```

Change these to your actual dev setup:
```
SECRET_KEY=<your-dev-secret>           # or generate: openssl rand -hex 32
MONGO_USERNAME=<your-dev-mongo-user>
MONGO_PASSWORD=<your-dev-mongo-pass>
SUPERADMIN_EMAIL=<your-dev-admin>
SUPERADMIN_PASSWORD=<your-dev-admin-pass>
```

Then:
```bash
docker-compose -f docker-compose.local.yml up
```

---

### 2. Switch to Production

```bash
./switch-env.sh prod
```

Output:
```
⚠️  PRODUCTION MODE ACTIVATED
   Before running: Review and update these in fastApiProject/.env:
   - SECRET_KEY (generate new one: openssl rand -hex 32)
   - MONGO_USERNAME, MONGO_PASSWORD, MONGO_HOST
   - All API keys and credentials
   - FRONTEND_BASE_URL and ALLOWED_ORIGINS
   - SUPERADMIN_EMAIL and SUPERADMIN_PASSWORD
```

Then **manually edit** `fastApiProject/.env`:
```bash
nano fastApiProject/.env
```

Replace these placeholders with real values:
```
SECRET_KEY=GENERATE-NEW-STRONG-SECRET-RUN-openssl-rand-hex-32
MONGO_USERNAME=prod_user
MONGO_PASSWORD=YOUR-ACTUAL-PROD-PASSWORD
MONGO_HOST=your.mongodb.host
FRONTEND_BASE_URL=https://yourapp.com
ALLOWED_ORIGINS=https://yourapp.com,https://www.yourapp.com
AWS_ACCESS_KEY_ID=YOUR-REAL-KEY
AWS_SECRET_ACCESS_KEY=YOUR-REAL-SECRET
SUPERADMIN_EMAIL=real-admin@example.com
SUPERADMIN_PASSWORD=REAL-PROD-PASSWORD
```

Then:
```bash
docker-compose -f docker-compose.yml up
```

---

## What Gets Auto-Set by APP_ENV

### When APP_ENV=dev:

| Setting | Value | Auto? |
|---------|-------|-------|
| `HTTPS_ENABLED` | `false` | ✅ Yes (from APP_ENV) |
| `COOKIE_SECURE` | `false` | ✅ Yes (derives from HTTPS_ENABLED) |
| `COOKIE_SAMESITE` | `lax` | ✅ Yes (derives from HTTPS_ENABLED) |
| `FRONTEND_BASE_URL` | `http://localhost:3000` | ✅ Via template |
| `ALLOWED_ORIGINS` | `localhost:3000` | ✅ Via template |
| `MONGO_HOST` | `mongodb` (local container) | ✅ Via template |
| `NODE_ENV` | `dev` | ✅ Via template |

### When APP_ENV=prod:

| Setting | Value | Auto? |
|---------|-------|-------|
| `HTTPS_ENABLED` | `true` | ✅ Yes (from APP_ENV) |
| `COOKIE_SECURE` | `true` | ✅ Yes (derives from HTTPS_ENABLED) |
| `COOKIE_SAMESITE` | `none` | ✅ Yes (derives from HTTPS_ENABLED) |
| `FRONTEND_BASE_URL` | PLACEHOLDER (you edit) | ⚠️ Manual |
| `ALLOWED_ORIGINS` | PLACEHOLDER (you edit) | ⚠️ Manual |
| `MONGO_HOST` | PLACEHOLDER (you edit) | ⚠️ Manual |
| API Keys (all) | PLACEHOLDER (you edit) | ⚠️ Manual |

---

## Safety Features

### Automatic Backup
Every switch creates a backup:
```
fastApiProject/.env.backup.20260609-094521
```

You can restore if needed:
```bash
cp fastApiProject/.env.backup.20260609-094521 fastApiProject/.env
```

### Production Warnings
Switching to prod:
1. Warns you about required edits
2. Does NOT auto-run compose
3. Requires you to manually verify settings before deploying

### Cannot Accidentally Leak Secrets
- `.env.dev` has fake/placeholder credentials
- `.env.prod` has `REPLACE-` markers (visual alerts)
- Secrets must be manually added (no defaults)

---

## Development Workflow Example

```bash
# Start: switch to dev
./switch-env.sh dev

# Compose will use docker-compose.local.yml with:
# - App running on localhost:3000 (frontend) + localhost:8002 (API)
# - Test MongoDB in container
# - Volume mounts for live code changes
docker-compose -f docker-compose.local.yml up

# Make code changes (hot-reload active)
# ...

# Test locally
curl http://localhost:8002/api/docs

# Commit changes with pre-commit checks
git add .
git commit -m "feature: xyz"

# Switch back to prod to test production config (no deploy)
./switch-env.sh prod
# (view settings, don't deploy)

# Back to dev
./switch-env.sh dev
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Script says "Template not found" | Ensure `.env.dev` and `.env.prod` exist in `fastApiProject/` |
| Forgot which env I'm in | Run: `grep "^APP_ENV=" fastApiProject/.env` |
| Need to restore previous state | `cp fastApiProject/.env.backup.YYYYMMDD-HHMMSS fastApiProject/.env` |
| Switched to prod but frontend still points to localhost | You forgot to edit `FRONTEND_BASE_URL` and `NEXT_PUBLIC_API_BASE_URL` in `.env` |
| Compose won't start after switch | Run: `docker-compose config` to validate syntax |
| CORS errors in production | Check `ALLOWED_ORIGINS` matches your actual frontend domain in prod .env |

---

## Config.py Behavior (Developers)

Backend config now uses `APP_ENV` as authority:

```python
# In config.py:
APP_ENV = os.getenv("APP_ENV", "dev")  # Source of truth

# HTTPS_ENABLED auto-derived (can be overridden):
@property
def HTTPS_ENABLED(self) -> bool:
    explicit = os.getenv("HTTPS_ENABLED", "").lower()
    if explicit in ("true", "false"):
        return explicit == "true"
    # Auto-derive from APP_ENV
    return self.APP_ENV == "prod"

# Cookie flags auto-derived from HTTPS_ENABLED:
@property
def COOKIE_SECURE(self) -> bool:
    return self.HTTPS_ENABLED

@property
def COOKIE_SAMESITE(self) -> str:
    return "none" if self.HTTPS_ENABLED else "lax"
```

If you need to override `HTTPS_ENABLED` (rare):
```bash
# In .env, after APP_ENV:
APP_ENV=dev
HTTPS_ENABLED=true   # Override: use HTTPS in dev for testing
```

---

## File Structure

```
AI-Education-Suite/
├── switch-env.sh                    ← Run this to switch
├── fastApiProject/
│   ├── .env                         ← Currently active (auto-generated)
│   ├── .env.dev                     ← Dev template (committ-safe)
│   ├── .env.prod                    ← Prod template (never commit secrets)
│   ├── .env.backup.YYYYMMDD-HHMMSS  ← Auto-created on each switch
│   └── app/core/config.py           ← Reads APP_ENV as authority
├── docker-compose.yml               ← Prod (no hardcoded ENV anymore)
└── docker-compose.local.yml          ← Dev (no hardcoded ENV anymore)
```

---

## CI/CD Integration (GitHub Actions)

Workflows can use:
```bash
# In workflow step:
./switch-env.sh dev
# Then run tests
docker-compose -f docker-compose.local.yml up -d
pytest app/tests
```

---

## Summary: One-Variable Control

| Task | Before | After |
|------|--------|-------|
| Switch to dev | Edit 3+ files | `./switch-env.sh dev` |
| Switch to prod | Edit 3+ files + compose | `./switch-env.sh prod` + edit secrets |
| Know current mode | Grep multiple files | `grep APP_ENV fastApiProject/.env` |
| Auto-derive HTTPS | Manual | ✅ APP_ENV → HTTPS_ENABLED |
| Backup on switch | Manual | ✅ Auto-created |
| Safe production edit | Risky | ✅ Warns you, requires manual edit |

---

## Next Steps

1. **Commit new files:**
   ```bash
   git add fastApiProject/.env.dev fastApiProject/.env.prod switch-env.sh
   git commit -m "[ops] environment switching: single APP_ENV control"
   ```

2. **Test the switch:**
   ```bash
   ./switch-env.sh dev
   # Verify frontend .env.local still works with localhost
   docker-compose -f docker-compose.local.yml up
   ```

3. **Document in team:**
   - Link team to this guide
   - Mention: `./switch-env.sh --help` gives usage

4. **Future: Automate CI**
   - Add `./switch-env.sh dev` to pre-test workflow
   - Add env validation in CI pipeline
