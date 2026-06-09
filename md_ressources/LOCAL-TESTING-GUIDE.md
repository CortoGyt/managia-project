# Local Development & Testing Guide

## Overview

This guide explains how to test the AI Education Suite locally while production runs on EC2.

**Current Status:**
- ✅ **Production**: Running on EC2 IP `16.192.3.43` (all 40 validation tests passing)
- 🟡 **Local Development**: Docker containers available but require database setup

---

## Quick Start: Run Locally

### Option 1: Full Local Stack (MongoDB + FastAPI + React)

```bash
cd ~/AI-Education-Suite

# Ensure you're in dev mode
./switch-env.sh dev

# Start all services with live reload
docker-compose -f docker-compose.test.yml up -d

# Wait for services to initialize
sleep 10

# Check status
docker ps

# View logs
docker-compose -f docker-compose.test.yml logs -f
```

### Expected Services

| Service | Port | URL |
|---------|------|-----|
| React Frontend | 3000 | http://localhost:3000 |
| FastAPI Backend | 8002 | http://localhost:8002 |
| MongoDB | 27017 | mongodb://localhost:27017 |
| Nginx (local) | 80 | http://localhost |

### Option 2: Local Development (No Docker)

```bash
cd ~/AI-Education-Suite/fastApiProject

# Install Python dependencies
pip install -r requirements-dev.txt

# Ensure MongoDB is running (either local install or docker)
# If using docker: docker run -d -p 27017:27017 -e MONGO_INITDB_ROOT_USERNAME=isen -e MONGO_INITDB_ROOT_PASSWORD=supersecur mongo

# Set environment to development
export APP_ENV=dev

# Run FastAPI directly
python main.py

# In another terminal, run React
cd ../reactapp
npm install
npm run dev
```

---

## Testing Strategies

### 1. Manual API Testing

#### Test Health Endpoint

```bash
# Direct API (when running on port 8002)
curl http://localhost:8002/api/health

# Expected response:
# {"status":"healthy","services":{"mongodb":"connected"}}
```

#### Test Authentication

```bash
# Create user/login
curl -X POST http://localhost:8002/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "password": "TestPass123!"  # pragma: allowlist secret
  }'

# Expected: 201 Created with user details

# Login
curl -X POST http://localhost:8002/api/auth/login \
  -H "Content-Type: application/json" \
  -c cookies.txt \
  -d '{
    "email": "test@example.com",
    "password": "TestPass123!"  # pragma: allowlist secret
  }'

# Expected: 200 OK with token in HttpOnly cookie
```

#### Test CRUD Operations

```bash
# Create a prompt
curl -X POST http://localhost:8002/api/prompts \
  -H "Content-Type: application/json" \
  -b cookies.txt \
  -d '{
    "title": "Test Prompt",
    "content": "What is AI?"
  }'

# Get prompts
curl http://localhost:8002/api/prompts \
  -b cookies.txt

# Update prompt
curl -X PUT http://localhost:8002/api/prompts/<id> \
  -H "Content-Type: application/json" \
  -b cookies.txt \
  -d '{"title": "Updated Title"}'

# Delete prompt
curl -X DELETE http://localhost:8002/api/prompts/<id> \
  -b cookies.txt
```

### 2. Automated Testing with pytest

#### Run All Tests

```bash
cd ~/AI-Education-Suite/fastApiProject

# Run pytest
pytest app/tests -v

# Expected output:
# test_health.py::test_health PASSED
# test_auth.py::test_login PASSED
# ...
```

#### Run Specific Test Module

```bash
# Test authentication only
pytest app/tests/test_auth.py -v

# Test CRUD operations
pytest app/tests/test_crud.py -v

# Test with output
pytest app/tests -v -s
```

#### Run with Coverage Report

```bash
pytest app/tests --cov=app --cov-report=html

# View report
open htmlcov/index.html
```

### 3. Integration Testing

#### Test Frontend + Backend Together

```bash
# Start full stack
docker-compose -f docker-compose.test.yml up -d

# Access React frontend
open http://localhost:3000

# Try these flows manually:
# 1. Register new account
# 2. Login
# 3. Create a prompt
# 4. View prompts
# 5. Edit prompt
# 6. Delete prompt
# 7. Logout
```

#### Test API Response Times

```bash
# Using Apache Bench
ab -n 100 -c 10 http://localhost:8002/api/health

# Using curl with timing
curl -w "@curl-format.txt" -o /dev/null -s http://localhost:8002/api/health

# curl-format.txt content:
# time_namelookup:  %{time_namelookup}\n
# time_connect:     %{time_connect}\n
# time_appconnect:  %{time_appconnect}\n
# time_pretransfer: %{time_pretransfer}\n
# time_redirect:    %{time_redirect}\n
# time_starttransfer: %{time_starttransfer}\n
# ------
# time_total:       %{time_total}\n
```

### 4. Browser Testing

```bash
# Frontend tests (if Jest/Vitest configured)
cd ~/AI-Education-Suite/reactapp

npm test

# E2E tests (if Cypress configured)
npm run cypress

# Visual inspection
npm run dev
# Then open http://localhost:3000 and test manually
```

### 5. Security Testing

#### Check for Exposed Secrets

```bash
# Run pre-commit checks
pre-commit run --all-files

# Should show: All files passed

# Check for hardcoded credentials
grep -r "password\|token\|secret" fastApiProject/app --include="*.py" | grep -v "# " | grep -v "test"
```

#### Test CORS Headers

```bash
# Should allow same-origin
curl -H "Origin: http://localhost:3000" \
  -H "Access-Control-Request-Method: GET" \
  -v http://localhost:8002/api/health

# Check response headers include:
# Access-Control-Allow-Origin: http://localhost:3000
# Access-Control-Allow-Credentials: true
```

#### Test Cookie Security

```bash
# After login, check cookie attributes
curl -i -X POST http://localhost:8002/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"TestPass123!"}' # pragma: allowlist secret

# Expected headers (in dev mode):
# Set-Cookie: session=...; Path=/; SameSite=Lax; HttpOnly
```

---

## Debugging

### API Not Responding

```bash
# Check if container is running
docker ps | grep api

# View API logs
docker logs api -f --tail 50

# Common issues:
# 1. Port already in use
lsof -i :8002

# 2. MongoDB not running
docker ps | grep mongodb

# 3. Environment variables not set
docker exec api env | grep MONGO
```

### Database Connection Issues

```bash
# Check MongoDB is accessible
docker exec api mongo mongodb://isen:supersecur@mongodb:27017/managia --eval "db.adminCommand('ping')"  # pragma: allowlist secret

# View MongoDB logs
docker logs mongodb -f --tail 50

# Check collections exist
docker exec mongodb mongo managia --eval "db.getCollectionNames()"
```

### React Component Not Loading

```bash
# Check React logs
docker logs react -f --tail 50

# Check browser console for errors
# Open DevTools (F12) → Console tab

# Verify API connection
# In browser console: fetch('http://localhost:8002/api/health').then(r => r.json()).then(console.log)
```

### Tests Failing

```bash
# Run with verbose output
pytest app/tests -vv -s

# Run specific test
pytest app/tests/test_auth.py::test_login -vv

# Show print statements
pytest -s app/tests

# Stop on first failure
pytest -x app/tests

# Debug mode with pdb
pytest --pdb app/tests
```

---

## Common Testing Scenarios

### Scenario 1: Test User Registration → Login → Create Content

```bash
# 1. Register
REGISTER=$(curl -s -X POST http://localhost:8002/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "newuser@example.com",
    "password": "TestPass123!"  # pragma: allowlist secret
  }')

echo "Registration: $REGISTER"

# 2. Login and capture cookie
curl -s -X POST http://localhost:8002/api/auth/login \
  -H "Content-Type: application/json" \
  -c cookies.txt \
  -d '{
    "email": "newuser@example.com",
    "password": "TestPass123!"  # pragma: allowlist secret
  }'

# 3. Create prompt
curl -s -X POST http://localhost:8002/api/prompts \
  -H "Content-Type: application/json" \
  -b cookies.txt \
  -d '{
    "title": "My First Prompt",
    "content": "Explain quantum computing"
  }' | python3 -m json.tool

# 4. List prompts
curl -s http://localhost:8002/api/prompts \
  -b cookies.txt | python3 -m json.tool
```

### Scenario 2: Test with Sample Data

```bash
# Create multiple test users and data
for i in {1..5}; do
  curl -s -X POST http://localhost:8002/api/auth/register \
    -H "Content-Type: application/json" \
    -d "{
      \"email\": \"user$i@example.com\",
      \"password\": \"TestPass123!\"
    }" > /dev/null
  echo "Created user$i"
done

# Load test data
python scripts/generate_signup_link.py
```

### Scenario 3: Performance Testing

```bash
# Install load testing tool
pip install locust

# Create locustfile.py
cat > locustfile.py << 'EOF'
from locust import HttpUser, task, between

class WebsiteUser(HttpUser):
    wait_time = between(1, 5)

    @task
    def health_check(self):
        self.client.get("/api/health")

    @task(3)
    def list_prompts(self):
        self.client.get("/api/prompts")
EOF

# Run load test
locust -f locustfile.py --host=http://localhost:8002

# Access web UI: http://localhost:8089
# Set number of users and spawn rate, then start
```

---

## Test Data Management

### Reset Database to Clean State

```bash
# WARNING: Deletes all data

# 1. Stop containers
docker-compose -f docker-compose.test.yml down -v

# 2. Start fresh
docker-compose -f docker-compose.test.yml up -d

# 3. Wait for initialization
sleep 10

# 4. Verify empty
curl http://localhost:8002/api/prompts -b cookies.txt
```

### Backup Test Data

```bash
# Before running tests
docker exec mongodb mongodump \
  --uri="mongodb://isen:supersecur@mongodb:27017/managia?authSource=admin" \  # pragma: allowlist secret
  --out="/data/test-backup-$(date +%s)"

# After tests, restore if needed
docker exec mongodb mongorestore \
  --uri="mongodb://isen:supersecur@mongodb:27017/managia?authSource=admin" \  # pragma: allowlist secret
  /data/test-backup-<timestamp>
```

---

## Continuous Integration Testing

### Pre-commit Hooks

```bash
# Install pre-commit
pip install pre-commit

# Set up hooks
pre-commit install

# Run hooks on all files
pre-commit run --all-files

# Hooks include:
# - detect-secrets: Scans for exposed credentials
# - trailing-whitespace: Removes extra spaces
# - end-of-file-fixer: Ensures files end with newline
# - check-yaml: Validates YAML syntax
# - pytest: Runs tests
```

### GitHub Actions CI

The project includes `.github/workflows/ci.yml` which:
- Runs on every push to `dev` branch
- Executes pre-commit checks
- Runs pytest test suite
- Reports results

View results at: https://github.com/[owner]/[repo]/actions

---

## Switching Between Local & Production

### Run Locally

```bash
./switch-env.sh dev

docker-compose -f docker-compose.test.yml up -d

# Frontend at http://localhost:3000
# API at http://localhost:8002
```

### Deploy to Production

```bash
./switch-env.sh prod

# Then on EC2:
cd ~/managia-project
docker-compose down
docker-compose build
docker-compose up -d

# Frontend at http://16.192.3.43
# API at http://16.192.3.43/api
```

---

## Testing Checklist

```
BEFORE COMMIT:
☐ Run pre-commit: pre-commit run --all-files
☐ Run pytest: pytest app/tests -v
☐ Check coverage: pytest --cov=app
☐ No hardcoded secrets: grep -r "password\|token" . --include="*.py"

BEFORE LOCAL DEPLOYMENT:
☐ Verify environment: grep APP_ENV fastApiProject/.env
☐ Test health check: curl http://localhost:8002/api/health
☐ Test login flow: manual or script
☐ Test CRUD operations
☐ Check browser console for errors

BEFORE PRODUCTION DEPLOYMENT:
☐ All local tests passing
☐ Switch to prod environment: ./switch-env.sh prod
☐ Verify .env values are correct
☐ Build Docker images: docker-compose build
☐ Test on EC2: verify http://16.192.3.43/api/health
☐ Monitor for 1 hour: check error logs
☐ Alert team if issues found
```

---

## Useful Commands Reference

```bash
# View all containers and status
docker ps -a

# View logs for a service
docker logs -f <service-name>

# Execute command in container
docker exec <container-name> <command>

# Stop all services
docker-compose -f docker-compose.test.yml down

# Remove volumes (WARNING: deletes data)
docker-compose -f docker-compose.test.yml down -v

# View environment variables in container
docker exec api env

# Access MongoDB shell
docker exec -it mongodb mongo managia

# Run curl from inside container
docker exec api curl http://localhost:8000/api/health

# Check network connectivity between containers
docker exec api ping mongodb
```

---

## Next Steps

1. **For Active Development**: Use `docker-compose.test.yml` with live reload
2. **For Testing**: Run `pytest app/tests -v` before each commit
3. **For Deployment**: Use `docker-compose.yml` on EC2 (already deployed and running)
4. **For Production Issues**: Check MAINTENANCE-PROCEDURES.md

---

**Current Setup**: Production deployed ✅ | Local testing available 🟡 | CI/CD running ✅

For production status, see: http://16.192.3.43
For development, use: `docker-compose -f docker-compose.test.yml`

**Last Updated**: June 9, 2026
