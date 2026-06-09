PRECOMMIT & SECRETS BASELINE — Setup and Maintenance
=====================================================

Purpose
-------
- Make `pre-commit` + `detect-secrets` baseline reliable across dev machines and CI.
- Prevent accidental secret leaks, keep CI green, manage false positives.

Project Setup (AI-Education-Suite)
----------------------------------
**Backend:** FastAPI (Python 3.11 in CI; use 3.10.19 locally if needed)
**Frontend:** React/Next.js (Node.js, ESLint/TypeScript)
**CI:** GitHub Actions (`.github/workflows/ci.yml` and others)
**Secret scanning:** `detect-secrets` v1.5.0 with `.secrets.baseline`
**Environments:**
  - Dev: `.mangiavenv` venv
  - Dev deps: `fastApiProject/requirements-dev.txt`
  - Prod deps: `fastApiProject/requirements.txt`
  - Node: `package.json` devDeps

Current State (Status)
----------------------
✅ `.pre-commit-config.yaml` configured with detect-secrets v1.5.0
✅ `.secrets.baseline` initialized with 27 detectors (AWS, Azure, GitHub tokens, JWT, crypto keys, etc.)
✅ GitHub Actions CI jobs exist
❌ **MISSING:** `pre-commit install` not yet run in CI; no pre-commit step in workflows
❌ **MISSING:** No CI step to enforce pre-commit run on every push

Explicit Setup Steps
--------------------

### Phase 1: Validate Local Environment
1. **Install pre-commit** in active venv:
   ```bash
   source .mangiavenv/bin/activate
   pip install pre-commit==4.1.0
   ```

2. **Install git hooks** (runs on `git commit`):
   ```bash
   pre-commit install
   ```

3. **Test hooks on all files** (first-time baseline run):
   ```bash
   pre-commit run --all-files
   ```

4. **Review first-run output:**
   - If detect-secrets flags files: review each one (see Phase 2 below).
   - If trailing-whitespace/end-of-file-fixer fails: auto-fixes on next run.
   - If check-yaml fails: fix YAML syntax in flagged files.

### Phase 2: Manage Baseline (Approve False Positives Only)
When detect-secrets flags a string:

**If real secret:**
1. Identify source (where secret came from).
2. Rotate credential immediately (invalidate old token/key).
3. Remove flagged secret from code/config (don't commit it).
4. Create GitHub issue: `[Security] Secret rotation: {service}` with ticket link.
5. Re-run `pre-commit run --all-files` to verify clean.

**If false positive** (e.g., test mock value, placeholder):
1. **Verify false positive locally:**
   ```bash
   detect-secrets scan --baseline .secrets.baseline | grep {file-path}
   ```
2. **Add to baseline** (with rationale):
   ```bash
   detect-secrets scan --update .secrets.baseline --all-files
   ```
3. **Commit baseline update** with message:
   ```
   [security] update baseline: false positive in {file}
   reason: {why it's not a secret, e.g., "test mock JWT value, not a real token"}
   ref: {ticket number if exists}
   ```
4. **Push to PR** with explanation in description. Require review + approval before merge.

### Phase 3: Integrate pre-commit into CI
Add step to **`.github/workflows/ci.yml`** (after `actions/checkout` and setup steps):
```yaml
- name: Install pre-commit
  run: pip install pre-commit==4.1.0

- name: Run pre-commit (all files)
  run: pre-commit run --all-files
```

Ensure CI job uses **Python 3.11** (matches current `ci.yml` setup).

### Phase 4: Document Baseline Policy
Add to `CONTRIBUTING.md` or team wiki:
- Baseline edits require PR + approval (no direct pushes).
- Small baseline diffs only; include rationale in commit message.
- Never use `detect-secrets scan --all-files > .secrets.baseline` (overwrites without reason).
- On secret rotation: update baseline + reference ticket in PR.

### Phase 5: Maintenance (Monthly)
- Check for updates: `pip install --upgrade pre-commit detect-secrets`
- Test upgrades in feature branch first.
- Run `pre-commit run --all-files` after upgrade and commit if baseline changes.

Troubleshooting
---------------

| Problem | Solution |
|---------|----------|
| Local hook passes, CI fails | Python version mismatch (3.10 vs 3.11). Use 3.11 in venv or update CI to 3.10. |
| detect-secrets reports `error: reading baseline` | Delete `.secrets.baseline` and regenerate with `detect-secrets scan > .secrets.baseline` then re-baseline. |
| Hook too slow on CI | Add caching for pip/pre-commit, or run on PR only (not on every commit). |
| False positive appears 10 times | Check if baseline generation is broken; regenerate. |
| Merge conflicts in `.secrets.baseline` | Don't manually edit. Regenerate baseline on main, then re-baseline feature branch. |

Safety Notes
-----------
- **Never delete `.secrets.baseline` blindly.** Always regenerate with `detect-secrets scan`.
- **Never use empty filter in any DB operations.** See `CRITICAL-database-safety.md`.
- **Review every baseline change.** Approvals required to prevent secret leaks via baseline.
- **Rotate immediately on real secrets.** Do not commit secrets even temporarily.

Commands Reference
------------------
```bash
# Install and activate
source .mangiavenv/bin/activate
pip install pre-commit==4.1.0
pre-commit install

# Test (all files)
pre-commit run --all-files

# Test (only staged files)
pre-commit run

# Update baseline
detect-secrets scan --update .secrets.baseline --all-files

# View baseline config
cat .secrets.baseline | head -100

# Regenerate baseline from scratch (careful!)
detect-secrets scan --all-files > .secrets.baseline
```

Baseline Content (27 Detectors)
------------------------------
Currently enabled detectors in `.secrets.baseline`:
- AWS (AccessKey, SecretKey)
- Azure (Storage keys)
- GitHub tokens
- GitLab tokens
- Basic Auth (HTTP)
- JWT tokens
- OpenAI API keys
- Private keys (PEM, RSA)
- Slack, Twilio, Stripe tokens
- Plus 12 more entropy-based detectors

**No exceptions** to detectors currently configured. If false positive rate too high, adjust in `.pre-commit-config.yaml` only after team review.

Record of Changes
-----------------
- v1 (2026-06-09): Rebuilt with project context (FastAPI + React, Python 3.11 CI, detect-secrets v1.5.0, GitHub Actions)
  - Added local setup (Phase 1)
  - Added baseline management (Phase 2)
  - Added CI integration template (Phase 3)
  - Added troubleshooting matrix
  - Flagged missing CI step (pre-commit not yet enforced in workflows)
