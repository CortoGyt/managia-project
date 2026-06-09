AI-Education-Suite Environment and Runtime README
Version date: 2026-06-09
Scope: current observed state, no code changes

1. Purpose
This README documents how the app currently runs, how environment behavior is decided, and where dev/prod switching really happens today.

It is designed to answer one operational question:

If I want to switch between dev and prod, where do I change things right now?
Short answer: today, switching is distributed across multiple files and workflows. There is no single authoritative variable yet.

2. High-Level Architecture
2.1 Main Components
Frontend: Next.js app in reactapp
Backend: FastAPI app in fastApiProject
Database: MongoDB service defined in compose files
Reverse proxy: Nginx config in default.conf
CI/CD: GitHub workflows in workflows
2.2 Runtime Traffic Path
Browser requests frontend through Nginx or direct frontend port depending on environment.
Frontend calls backend API using NEXT_PUBLIC_API_BASE_URL values defined at build/runtime depending on context.
Backend connects to MongoDB using credentials and host from environment variables.
Backend issues auth cookies with security flags derived from HTTPS-related env settings.
3. Environment Model: What Exists Today
3.1 Variables Seen in Use
ENV
NODE_ENV
HTTPS_ENABLED
ALLOWED_ORIGINS
FRONTEND_BASE_URL
NEXT_PUBLIC_API_BASE_URL
MONGO_USERNAME, MONGO_PASSWORD, MONGO_DB, MONGO_HOST
AWS and mail-related variables for provider choice and link generation
3.2 Important Reality
ENV is read by backend settings: config.py:16
NODE_ENV is present in env files, but backend core behavior is not primarily keyed to NODE_ENV.
Frontend API base is largely determined at build-time in Docker build path.
Compose selection and workflow path currently act as the strongest environment selector.
4. Source-of-Truth Inventory by Layer
4.1 Docker Compose Layer
A) Production-like compose
File: docker-compose.yml

Relevant behavior:

Backend uses env file .env via env_file: docker-compose.yml:44
Backend forces ENV=production: docker-compose.yml:47
Frontend build ARG sets NEXT_PUBLIC_API_BASE_URL to public host: docker-compose.yml:59
Mongo root init variables come from compose interpolation of root env vars: docker-compose.yml:8
B) Test/dev-like compose
File: docker-compose.test.yml

Relevant behavior:

Backend image built with dev requirements: docker-compose.test.yml:23
Backend also forces ENV=production: docker-compose.test.yml:40
Frontend API base points to localhost: docker-compose.test.yml:48, docker-compose.test.yml:53
More local bind mounts and exposed ports suitable for local/CI behavior.
Operational consequence:

Both compose files set ENV=production, so ENV is not currently a meaningful global mode switch.
Frontend endpoint changes between files, so compose file selection implicitly controls mode behavior.
4.2 Backend Configuration Layer
A) Main settings file
File: config.py

Key points:

Loads env from fastApiProject-level .env path: config.py:9
Reads ENV with default development: config.py:16
Reads HTTPS_ENABLED and derives cookie flags:
COOKIE_SECURE: config.py:25
COOKIE_SAMESITE: config.py:29
Reads Mongo settings from env: config.py:31
Fails fast if SECRET_KEY missing/default: config.py:63
Fails fast if Mongo credentials missing: config.py:66
B) App startup and CORS
File: main.py

Key points:

Loads dotenv at startup: main.py:41
Root path set to /api: main.py:48
CORS origins come from ALLOWED_ORIGINS: main.py:80
Uvicorn startup path binds port 8002: main.py:179
C) Cookie security behavior
File: login.py

Key points:

Cookie secure and samesite rely on settings computed from HTTPS_ENABLED: login.py:44
D) Backend-generated links
Files:

user_service.py:49
mail_service.py:37
generate_signup_link.py:47
Key points:

Invite/signup URLs can depend on FRONTEND_BASE_URL or APP_BASE_URL.
If these are not aligned with selected environment, users get links to wrong host.
4.3 Frontend Configuration Layer
A) Docker build behavior
File: Dockerfilereact

Key points:

NEXT_PUBLIC_API_BASE_URL is accepted as build ARG: Dockerfilereact:8
Promoted to ENV in build stage: Dockerfilereact:9
Next.js production build runs with that value: Dockerfilereact:21
Operational consequence:

In Docker production flow, API base is effectively baked during image build.
Changing runtime env without rebuild may not update frontend API target.
B) Local frontend
File: .env.local:2

Key point:

Local next dev flow uses NEXT_PUBLIC_API_BASE_URL from this file.
C) Frontend call surface
Many frontend files use process.env.NEXT_PUBLIC_API_BASE_URL for API calls.
This centralizes call URL usage in code, but the value source still differs by execution path.

4.4 Nginx Gateway Layer
File: default.conf

Key points:

FastAPI upstream points to fastapi:8000: default.conf:2
Backend container/application config points around 8002:
Dockerfileapi:17
Dockerfileapi:21
main.py:179
Risk:

Port mismatch between Nginx and backend can break API routing depending on actual container runtime behavior.
4.5 CI/CD Layer
A) CI tests
File: ci.yml

Key points:

CI test job injects env directly for tests: ci.yml:45
Not controlled by local dev/prod switch variable.
B) Docker test workflow
File: workflow_main.yml

Key points:

Writes root .env and .env dynamically.
Hardcodes NODE_ENV=dev in generated fastApi .env: workflow_main.yml:45
Uses test compose file for runtime: workflow_main.yml:50
C) Production deployment
File: deployment_prod.yml

Key points:

Trigger branch prod: deployment_prod.yml:6
Deploy uses docker compose on remote host: deployment_prod.yml:73
D) Staging deployment
File: deployement_staging.yml

Key points:

Trigger branch staging: deployement_staging.yml:6
Deploy uses docker compose on staging host: deployement_staging.yml:28
5. Current Environment Values Observed
5.1 FastAPI env file
File: .env

Observed notable values:

NODE_ENV=dev: .env:18
MONGO_HOST=mongodb: .env:19
FRONTEND_BASE_URL points to public IP: .env:41
ALLOWED_ORIGINS points localhost: .env:56
5.2 Root env file
File: .env

Observed similar values:

NODE_ENV=dev: .env:18
MONGO_HOST=mongodb: .env:19
FRONTEND_BASE_URL points to public IP: .env:41
ALLOWED_ORIGINS points localhost: .env:56
5.3 Frontend local env
File: .env.local

Observed value:

NEXT_PUBLIC_API_BASE_URL=http://localhost:8002/api: .env.local:2
6. Where Dev/Prod Switching Actually Happens Today
6.1 Primary switch in practice
You are effectively switching environment by choosing branch/workflow and compose file path:
Prod branch and production deployment workflow
Staging branch and staging deployment workflow
PR/test path with docker-compose.test.yml
6.2 Secondary required switches
Even after selecting compose/workflow, behavior still depends on:

Frontend API base URL source
ALLOWED_ORIGINS for backend CORS
FRONTEND_BASE_URL and APP_BASE_URL for generated links
HTTPS_ENABLED for cookie security flags
Nginx upstream port alignment
7. Why One Variable Is Not Working Yet
ENV is set to production in both compose files.
NODE_ENV exists but is not the backend mode authority.
Frontend URL is build-time in Docker path, not purely runtime.
CI/workflows inject their own environment files and overrides.
Gateway/backend port mismatch introduces an extra operational variable.
8. Operational Risks and Symptoms
Wrong frontend-to-backend endpoint after switching context.
Symptom: frontend requests wrong host or wrong port.
CORS failures due to ALLOWED_ORIGINS not matching frontend origin.
Symptom: blocked cookie/auth requests in browser.
Broken invite or signup links from mismatched FRONTEND_BASE_URL or APP_BASE_URL.
Auth cookie issues if HTTPS_ENABLED not aligned with actual TLS usage.
Nginx upstream mismatch causing API 502 or unreachable backend.
9. Practical Current-State Runbook
9.1 Local dev intent
Use test/dev compose path and local API URL values.
Verify:
.env.local:2
.env:56
.env:41
9.2 Production intent
Deploy via prod workflow path.
Verify:
Compose frontend build arg target
Backend CORS origin list includes real frontend domain
FRONTEND_BASE_URL and APP_BASE_URL point to production domain
HTTPS_ENABLED and cookie behavior match TLS reality
Nginx upstream backend port matches backend runtime
10. Proposed Single-Switch Target (Design Spec Only)
This is a design target, not yet implemented.

10.1 Desired canonical switch variable
APP_ENV with values dev or prod
10.2 Required derivations from APP_ENV
Backend ENV
HTTPS_ENABLED
ALLOWED_ORIGINS
FRONTEND_BASE_URL and APP_BASE_URL
NEXT_PUBLIC_API_BASE_URL source for frontend build/runtime path
Compose selection or compose override profile
CI workflow env generation path
10.3 Acceptance criteria for true one-point switch
Changing APP_ENV in one file flips all runtime and build targets.
No separate manual edits required in compose, frontend local env, or workflow templates.
Nginx/backend ports are consistent in all modes.
Generated links, CORS, cookies, and API routing all match selected mode.
11. Minimal File Set You Must Understand Before Implementing Single Switch
docker-compose.yml
docker-compose.test.yml
config.py
main.py
.env
Dockerfilereact
.env.local
default.conf
deployment_prod.yml
deployement_staging.yml
workflow_main.yml
ci.yml
12. Final Answer to Your Original Goal
Current single most influential switch point is deployment path plus compose file selection, not one variable.
To get a real one-variable dev/prod switch, environment, compose, frontend build URL, gateway, and CI env generation must be unified under one canonical variable and consistent derivation rules.
