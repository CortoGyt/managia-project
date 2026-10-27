# Contributing to AI-Education-Suite

## Code Quality & Security

### Pre-commit Hooks

All commits run through `pre-commit` hooks to catch secrets, formatting issues, and YAML errors **before** they reach the repository.

**Setup locally:**
```bash
source .mangiavenv/bin/activate
pip install pre-commit==4.1.0
pre-commit install
pre-commit run --all-files  # test all files once
```

After setup, hooks run automatically on `git commit`.

### Secrets & `.secrets.baseline`

We use `detect-secrets` to prevent accidental credential leaks.

**If detect-secrets flags your code on commit:**

1. **Is it a real secret?** (API key, token, password)
   - Rotate the credential immediately (mark as invalid).
   - Remove the secret from your code.
   - Create GitHub issue: `[Security] Secret rotation: {service}`.
   - Commit the clean code; CI will pass.

2. **Is it a false positive?** (test mock value, placeholder string, example)
   - Document why it's safe (test fixture, mock, not a real token).
   - Run: `detect-secrets scan --update .secrets.baseline --all-files`
   - Commit baseline change with message:
     ```
     [security] update baseline: false positive in {file}
     reason: {why not a secret, e.g., "test JWT mock"}
     ```
   - Include explanation in PR description.
   - **Requires review + approval before merge** (no self-merge).

### Baseline Review Policy

- Every `.secrets.baseline` edit must have a PR with justification.
- Keep diffs small and include rationale in commit message.
- Link to incident/ticket if rotating a real secret.
- Reviewers must approve before merge (prevents secret leaks via baseline).

## Testing

### Run Tests Locally

```bash
cd fastApiProject
pytest app/tests
```

### Run Full Pre-commit Check

```bash
pre-commit run --all-files
```

CI runs both pre-commit and pytest on every push.

## CI/CD Workflow

1. **Pre-commit step** runs first (detects secrets, formats code, validates YAML).
2. **Tests** run after pre-commit passes.
3. Build fails if either step fails.

## Documentation

- Update [PRECOMMIT-SECRETS-README.md](PRECOMMIT-SECRETS-README.md) when adding new secret detection rules.
- Update this file when changing baseline policy or adding new checks.

## Questions?

Refer to:
- Secrets setup: [PRECOMMIT-SECRETS-README.md](PRECOMMIT-SECRETS-README.md)
- Testing: [fastApiProject/README.md](fastApiProject/README.md)
- Architecture: [README.md](README.md)
