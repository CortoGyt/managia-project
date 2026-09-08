# AI Explorer — Copilot Instructions

## Project overview
AI Explorer is an AI platform built as part of the ManagIA Chair (LabISEN / Strate Design partnership).
Backend: Python (FastAPI/Flask). Uses EdenAI as the AI provider abstraction layer, MongoDB as the
primary datastore, and AWS for infrastructure (SSM Parameter Store, Route 53, IAM).

## Architecture
- **Factory pattern** for model configuration: `ModelConfigRepository` is the abstract interface,
  `MongoModelConfigRepository` is the concrete implementation. Follow this pattern when adding new
  repository types — don't hardcode DB access in services.
- **Service layer architecture**: business logic lives in services, not in route handlers/controllers.
  Route handlers should stay thin (parse input, call service, return response).
- MongoDB usage: respect ACID transaction boundaries and replica set behavior where transactions are used.
  Don't introduce writes that assume single-node semantics.
- Secrets and environment-specific config are read via **AWS SSM Parameter Store** — never hardcode
  credentials, endpoints, or environment values in code.

## Security conventions
- Follow **IAM least privilege**: when writing/suggesting AWS resource policies or IAM roles, scope
  permissions to only what's needed — never suggest wildcard (`*`) actions or resources.
- Auth cookies must be **HttpOnly**; be mindful of **XSS** vectors in anything touching user input or
  rendered output.
- Tokenizer calls should go through the existing fallback mechanism — don't bypass it with direct calls.

## Code style
- Prefer explicit, typed function signatures (type hints throughout).
- Follow existing patterns in the codebase before introducing a new abstraction — check for a similar
  service/repository before creating one from scratch.

## Commands
- Package manager: `pip` (`requirements.txt`)
- Run tests: `pytest`
- Lint: none configured yet — don't assume a linter/formatter is enforced
- Start server: `uvicorn main:app --host 0.0.0.0 --port 8000`

## Testing
- Framework: `pytest` + `pytest-asyncio`
- Location: `fastApiProject/app/tests/test_integration/` and `fastApiProject/app/tests/unit_test/`
- Mocking: `unittest.mock` + `monkeypatch`. EdenAI and boto3 calls are always mocked in unit tests.
- Integration tests hit a real MongoDB instance — do not mock Mongo in integration tests, but never point them at production.
- Pattern: at minimum, one happy-path test and one failure-mode test per new service/repository method.

## Error handling
- Base exception: `AppException`, with subclasses `ValidationException`, `AuthenticationException`,
  `AuthorizationException`, `ResourceNotFoundException`, `DuplicateResourceException`. Use/extend these
  rather than raising bare exceptions or introducing a parallel hierarchy.
- Domain-specific errors (e.g. `AIModelFactoryError`, `ModelNotFoundError`) live under `factory/domain/` —
  follow this convention for new domain-specific error types.
- All API error responses are JSON with `error type`, `message`, `status`, and `request_id` — don't
  hand-roll a different error response shape.
- `error_handler.py` is the global handler: it catches exceptions, logs them, and returns a sanitized
  client-facing message. Don't leak internal exception details (stack traces, raw DB errors) to the client.

## Logging
- Use the standard `logging` module — no bare `print()` in committed code.
- File logs: JSON format via `JSONFormatter`, level DEBUG, written to a rotating `app.log`
  (10MB max, 5 backups).
- Console logs: structured text, level INFO.
- `request_id` is injected via middleware context var — include it when adding new log statements in
  request-scoped code so logs stay correlatable.
- Never log secrets, SSM parameter values, or raw PII.

## API versioning
<!-- TODO: confirm approach once decided -->
- `TODO: URL-path versioning (/v1/...) vs header-based vs none yet?`
- Don't introduce breaking changes to existing endpoint contracts without an explicit version bump.

## Data migrations / schema changes
- Location: `scripts/` (e.g. `migration_phase1.py`, `verify_migration.py`, `sync_models_config.py`).
- Pattern: dry-run by default, JSON backup taken before applying any change, verification checks run
  after applying. Follow this pattern for any new migration script — don't write one that applies
  changes directly without a dry-run/backup/verify path.
- Schema changes should be additive/backward-compatible (MongoDB is schemaless, but application-level
  assumptions still need this discipline).
- Never run a migration script against production data directly — see Boundaries section.

## Technical Debt: organism_id vs. organization_id naming split (Verified 2026-07-22)

The codebase uses **two distinct field names** across models with a clean 2-bucket split:

**Bucket 1: User/Group/Preference scope** → use `organism_id`
- `User.organism_id` (backend Pydantic model)
- `Group.organism_id` (backend Pydantic model)
- `Preferences.organism_id` (backend Pydantic model)
- Frontend types.ts mirrors these exactly

**Bucket 2: Session/SessionTemplate scope** → use `organization_id`
- `Session.organization_id` (backend Pydantic model, frontend interface)
- `SessionTemplate.organization_id` (backend Pydantic model, frontend interface)
- Redis models also use `organization_id`

**Cross-model mapping (intentional):** When services create or scope sessions (see `session_service.py`, `session_template_service.py`), they explicitly map `User.organism_id` → `Session/SessionTemplate.organization_id`. This is correct behavior and tested.

**Important for future work:**
If you write code that moves organization context from a User/Group into a Session/SessionTemplate (or vice versa), **you must explicitly map the field names**. Assuming they are interchangeable or copying a pattern from User-model code into Session-model code without renaming will silently break.

**Isolated naming variants (not a concern):**
- `org_id`: Local variable/parameter shorthand in backend (647 occurrences) — safe to use as local naming
- `orgId` / `organizationId`: Frontend camelCase transformations in component state/hooks (28 occurrences) — safe, internal only
- `organisme_id`: French spelling variant in test function names only (3 occurrences) — not in production models

**Status:** Clean 2-bucket split, no model contains both field names. No refactoring needed; document this constraint for maintainers.

## Real user data and credentials — always confirm first

- **Never write to `users_db` (or any collection touching real, non-synthetic accounts) without
  pasting the exact command/query for explicit approval first** — this applies even during
  debugging, "quick tests," manual verification, or read-only-seeming investigation tasks. If a
  verification or debugging step seems to require creating, resetting, or logging in as a real
  account, STOP and propose the exact operation instead of running it.
- This rule has no "seems trivial" exception. A one-off password reset, a login attempt via script,
  or a "let me just check by doing X" action all require the same approval step as a full migration.
- If a task is scoped as investigation/verification only, treat any write operation discovered to be
  necessary as an explicit trigger to stop and ask — do not silently expand scope to "make the
  verification work."
- When reporting on database state (current values, what changed, timelines), always distinguish
  clearly between what you personally executed in this session (with the exact command) versus what
  you're inferring from evidence — never blend the two into a single narrative without flagging which
  is which.

## Boundaries — do not touch
- **Never modify production configuration, environment variables, or deployment files.**
- Never read, print, log, or suggest values for secrets/credentials (SSM parameters, `.env` files, API keys).
- Never generate or run AWS CLI commands that create/modify/delete production resources
  (e.g. Route 53 records, IAM roles/policies, prod SSM parameters) — propose the change as a diff/PR
  description instead, for a human to apply.

## Avoid duplicate CRUD-by-ID endpoints

- Before adding a new GET/PUT/DELETE/PATCH endpoint that takes a resource ID in its path
  (e.g. `/{id}`, `/{email}`), **check whether a scoped equivalent already exists** —
  in particular under `users_management.py` (the `/management/*` routes) for anything
  user-related, or in the domain's own service file for other resources.
- This codebase has a documented history of a secured, current_user-scoped endpoint being
  built alongside an older, unscoped one that was never removed (`/update/{email}` and
  `/by-email` in `users.py`, superseded by `/management/update/{user_email}` and
  `/management/user/{user_email}` for months without being deleted). The old route stayed
  reachable and vulnerable even though the frontend had already migrated away from it.
- If you find yourself writing a new endpoint that duplicates the shape of an existing one,
  stop and ask whether the existing one should be extended instead, or whether the old one
  should be deleted as part of the same change.
