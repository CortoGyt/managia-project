# Production Environment Verification Plan
## AI-Education-Suite on AWS EC2

**Last Updated:** 2026-06-09
**Scope:** Complete production setup validation and deployment readiness
**Goal:** Ensure prod environment works correctly on EC2 server

---

## Phase 1: Pre-Deployment Environment Audit (Local)

### 1.1 Verify Production Environment File

**Location:** `fastApiProject/.env.prod` (committed template)

**Checklist:**
```bash
# Run locally to verify structure
./switch-env.sh prod
cat fastApiProject/.env | head -20
```

**Verify these sections exist:**
- ✅ `APP_ENV=prod`
- ✅ `HTTPS_ENABLED=true`
- ✅ All `REPLACE-` markers for secrets
- ✅ Production domain placeholders

**Action Items:**
```
□ Confirm .env.prod is checked into git on prod branch
□ Verify all placeholders are clearly marked with REPLACE-
□ Check that no real secrets leaked into template
```

### 1.2 Validate Docker Compose Production Config

**File:** `docker-compose.yml`

**Checklist:**
```bash
# Validate syntax locally
docker-compose config > /dev/null && echo "✓ Valid" || echo "✗ Error"

# Check critical sections
grep -n "NEXT_PUBLIC_API_BASE_URL" docker-compose.yml
grep -n "upstream fastapi" nginx/conf.d/default.conf
```

**Verify:**
- ✅ Frontend build ARG: `NEXT_PUBLIC_API_BASE_URL=http://16.192.3.43/api`
- ✅ Nginx upstream: `fastapi:8000` (matches container port)
- ✅ MongoDB volumes: `/data/mongo:/data/db` (persistent storage)
- ✅ Uptime-Kuma included (monitoring)
- ✅ Health checks configured for MongoDB

**Action Items:**
```
□ Verify Docker Compose version compatibility with EC2 OS
□ Check that all image tags are specific (not `latest`)
□ Confirm volume mounts point to persistent storage locations
□ Validate network configuration (internal + external)
```

### 1.3 Test Config Derivation Logic

**File:** `fastApiProject/app/core/config.py`

**Test Locally:**
```bash
source .mangiavenv/bin/activate
python3 << 'EOF'
import sys
sys.path.insert(0, 'fastApiProject')
from app.core.config import settings

print(f"APP_ENV: {settings.APP_ENV}")
print(f"HTTPS_ENABLED: {settings.HTTPS_ENABLED}")
print(f"COOKIE_SAMESITE: {settings.COOKIE_SAMESITE}")
EOF
```

**Expected Results (Prod):**
```
APP_ENV: prod
HTTPS_ENABLED: True
COOKIE_SAMESITE: none
```

**Action Items:**
```
□ Confirm APP_ENV=prod triggers HTTPS_ENABLED=true
□ Verify COOKIE_SAMESITE=none (cross-origin cookies)
□ Check that config reads from .env file correctly
```

---

## Phase 2: AWS EC2 Infrastructure Audit

### 2.1 EC2 Instance Verification

**SSH to EC2:**
```bash
ssh -i ~/.ssh/managia-prod.pem ubuntu@16.192.3.43
```

**Checklist on EC2:**
```bash
# System info
uname -a                                    # OS version
docker --version && docker-compose --version
git --version

# Storage
df -h /                                     # Root disk space
df -h /data                                 # Data partition (if separate)
du -sh /data/mongo                          # Current MongoDB size

# Network
ip addr                                     # IP configuration
sudo iptables -L -n | grep -E "80|443|8080|8000|3000"

# Processes
ps aux | grep -E "docker|nginx"
```

**Expected Results:**
```
□ OS: Ubuntu 20.04+ (or similar)
□ Docker: 20.10+ (ideally 24+)
□ docker-compose: 2.0+ (or `docker compose` v2)
□ Git: 2.25+
□ Disk space: >50GB free
□ Ports open: 80, 443, 8080
□ MongoDB data dir: /data/mongo with sufficient space
```

**Action Items:**
```
□ If Docker missing: install Docker + docker-compose
□ If old Docker: upgrade (breaking changes possible)
□ If insufficient disk: plan storage expansion
□ If ports blocked: update security group
```

### 2.2 EC2 Security Group Configuration

**AWS Console → EC2 → Security Groups → (your sg)**

**Inbound Rules Needed:**
```
Protocol  | Port Range | Source        | Purpose
----------|------------|---------------|---------------------------
TCP       | 22         | Your IP       | SSH (restrict to your IPs!)
TCP       | 80         | 0.0.0.0/0     | HTTP (Nginx)
TCP       | 443        | 0.0.0.0/0     | HTTPS (when SSL ready)
TCP       | 8080       | 0.0.0.0/0     | Uptime Kuma (monitoring)
```

**Outbound:**
- ✅ Allow all (or at minimum: HTTPS to Docker Hub, DNS)

**Verification:**
```bash
# From EC2, test outbound
curl https://docker.io -I        # Should work
nslookup registry.hub.docker.com # DNS should resolve
```

**Action Items:**
```
□ Verify SSH rule exists (restrict source to your IPs)
□ Verify HTTP/HTTPS open to public (0.0.0.0/0)
□ Verify outbound allows Docker Hub, DNS, package managers
□ Document security group ID for reference
```

### 2.3 IAM & Credentials (EC2)

**Check AWS Credentials on EC2:**
```bash
# If using AWS SES for email, credentials should be in .env
# NOT in EC2 IAM role (for simplicity with docker-compose)

# Verify no hardcoded keys in running processes
ps aux | grep -i key
ps aux | grep -i secret
```

**Action Items:**
```
□ Confirm IAM user has no excessive permissions (principle of least privilege)
□ If using EC2 IAM role: ensure only needed permissions (SES, S3, CloudWatch)
□ Verify AWS credentials NOT in EC2 metadata (only in .env)
□ Test AWS SES access: verify recipient email addresses whitelisted
```

---

## Phase 3: Repository & Code Deployment

### 3.1 Clone & Branch Setup on EC2

**On EC2:**
```bash
cd ~
git clone git@github.com:YOUR_USER/AI-Education-Suite.git managia-project
cd managia-project

# Checkout prod branch
git branch -a                               # Verify prod exists
git checkout prod
git log --oneline | head -5                # Verify recent commits
```

**Expected:**
- ✅ `prod` branch exists and latest commit contains environment setup
- ✅ All files present: `fastApiProject/`, `reactapp/`, `docker-compose.yml`, etc.
- ✅ `.git/config` has SSH remote (not HTTPS)

**Troubleshooting:**
```bash
# If git clone fails: SSH key not set up
# If branch doesn't exist: push prod branch from local
# If old commit: git fetch && git pull origin prod
```

**Action Items:**
```
□ Verify prod branch tracking origin/prod
□ Confirm SSH key configured (no password prompts)
□ Test git pull (practice before cron/automation)
□ Verify file permissions (especially Dockerfile, scripts)
```

### 3.2 .env File Setup on EC2

**Critical: NEVER commit real .env**

**On EC2, create production .env:**
```bash
cd ~/managia-project

# Copy prod template as starting point
cp fastApiProject/.env.prod fastApiProject/.env

# Edit with REAL credentials
nano fastApiProject/.env
```

**MUST EDIT these values:**
```
# Generate new SECRET_KEY
SECRET_KEY="<output of: openssl rand -hex 32>"

# Set REAL database credentials
MONGO_USERNAME=prod_user_real
MONGO_PASSWORD=<STRONG_RANDOM_PASSWORD>
MONGO_HOST=mongodb       # or separate mongo server if not in container

# Set REAL production domain (no 16.192.3.43!)
FRONTEND_BASE_URL=https://your-domain.com
ALLOWED_ORIGINS=https://your-domain.com,https://www.your-domain.com

# Set REAL email settings
SES_FROM_EMAIL=noreply@your-domain.com
SES_TO_EMAIL=admin@your-domain.com
AWS_ACCESS_KEY_ID=<REAL_AWS_KEY>
AWS_SECRET_ACCESS_KEY=<REAL_AWS_SECRET>

# Set REAL API keys
OPENAI_API_KEY=sk-proj-<your-real-key>
EDEN_API_KEY=<your-real-token>
IMGBB_API_KEY=<your-real-key>

# Superadmin
SUPERADMIN_EMAIL=admin@your-domain.com
SUPERADMIN_PASSWORD=<STRONG_RANDOM_PASSWORD>
```

**File Permissions:**
```bash
chmod 600 fastApiProject/.env              # Read/write owner only
sudo chown ubuntu:ubuntu fastApiProject/.env
```

**Verify NO accidents:**
```bash
# Make sure you didn't commit .env
git status | grep ".env"                   # Should show nothing
git log --all -- fastApiProject/.env | wc -l # Should be 0

# Verify file is in .gitignore
grep "^fastApiProject/.env$" .gitignore
```

**Action Items:**
```
□ Generate and store new SECRET_KEY securely (1password, vault, etc.)
□ Set strong random passwords for MONGO_USERNAME/PASSWORD
□ Verify all domain names match actual EC2 IP or DNS
□ Confirm AWS SES credentials are valid (test email list whitelisted)
□ Verify API keys are active and not revoked
□ Set restrictive file permissions (600)
□ TRIPLE-CHECK .env not committed
```

---

## Phase 4: MongoDB Persistence & Backups

### 4.1 MongoDB Data Directory

**On EC2:**
```bash
# Create data directory if not exists
sudo mkdir -p /data/mongo
sudo chown 999:999 /data/mongo              # MongoDB container user
sudo chmod 755 /data/mongo

# Verify volume will persist
df /data/mongo                              # Check inode count, free space
```

**Expected:**
- ✅ Directory writable by container user (uid 999)
- ✅ At least 50GB free space (depends on expected data)
- ✅ On persistent storage (EBS, not instance store)

**Action Items:**
```
□ Confirm /data is on EBS volume (not instance store)
□ If instance store: migrate to EBS before going live
□ Set up CloudWatch alerts for disk usage >80%
□ Document backup procedure (Phase 5)
```

### 4.2 MongoDB Authentication

**When MongoDB starts for first time:**
```bash
# Docker Compose will initialize with MONGO_INITDB_ROOT_USERNAME/PASSWORD
# Verify after first container start
docker exec mongodb mongosh --username $MONGO_USERNAME --password $MONGO_PASSWORD --authenticationDatabase admin --eval "db.version()"
```

**Expected:**
- ✅ MongoDB version 5.0+
- ✅ Authentication working (no "unauthorized" error)

**Action Items:**
```
□ Before docker-compose up: verify .env has MONGO_USERNAME/PASSWORD set
□ After container starts: test authentication via mongosh
□ Create backup user (separate from root) for restore procedures
□ Document MongoDB connection string for external backups
```

---

## Phase 5: Docker Compose Dry-Run

### 5.1 Build & Start Containers

**On EC2:**
```bash
cd ~/managia-project

# Build images (first time, takes 5-10 min)
docker-compose build --no-cache

# Verify build success
docker images | grep -E "react|api|nginx"
```

**Expected:**
```
react                latest    <IMAGE_ID>  Built successfully
api                  latest    <IMAGE_ID>  Built successfully
nginx                latest    <IMAGE_ID>  (pulled, not built)
```

**Troubleshooting:**
```bash
# If build fails: check logs
docker-compose build --no-cache 2>&1 | tail -50

# Common errors:
# - Missing requirements: pip install fails → check requirements.txt
# - Node build error: npm install fails → check package.json
# - Port already in use: netstat -tulpn | grep LISTEN
```

**Action Items:**
```
□ Ensure builds succeed with no errors
□ Document build time (for CI/CD estimates)
□ If build slow: consider pre-built images instead of building
□ Verify all container images tagged correctly
```

### 5.2 Start Services

**On EC2:**
```bash
# Start all services
docker-compose up -d

# Wait 30-60 seconds for services to initialize
sleep 30

# Check status
docker-compose ps
docker-compose logs --tail=20
```

**Expected Output (docker-compose ps):**
```
NAME              COMMAND                  SERVICE      STATUS
mongodb           mongosh ...              mongo        Up (healthy)
api               uvicorn main:app ...     fastapi      Up
react             npm start (or next dev)  reactapp     Up
nginx             nginx -g daemon off      nginx        Up
uptime-kuma       node server.js           uptime-kuma  Up
```

**Expected Logs (docker-compose logs):**
- ✅ MongoDB: "initiate successful"
- ✅ FastAPI: "Uvicorn running on 0.0.0.0:8002"
- ✅ React: "compiled successfully" (or "ready - started server on 0.0.0.0:3000")
- ✅ Nginx: "master process started"

**Troubleshooting Common Issues:**

| Symptom | Cause | Fix |
|---------|-------|-----|
| MongoDB stuck "Unhealthy" | Initialization slow/failed | `docker logs mongodb` to check init script |
| FastAPI crashed | Missing env vars | Verify `fastApiProject/.env` exists and complete |
| React failed to build | Node dependency issue | Check `reactapp/package.json`, try `npm ci` |
| Nginx shows 502 | Can't reach upstream | Check `docker network ls` and `docker network inspect` |
| Port already in use | Another process on 80/443/8080 | `sudo lsof -i :80` to find and kill |

**Action Items:**
```
□ All containers reach "Up" state
□ MongoDB health check passes
□ No "Exit 1" or crash loops
□ Logs show normal startup messages
□ No error messages in logs (warnings OK)
```

### 5.3 Test API Connectivity

**From EC2 (internal):**
```bash
# Test FastAPI directly (through docker bridge)
curl -s http://localhost:8000/api/docs | head -20

# Test through Nginx (public endpoint)
curl -s http://localhost/api/docs | head -20

# Test React build
curl -s http://localhost/ | grep -i "react\|next" | head -5
```

**Expected:**
- ✅ FastAPI docs page loads (HTML with swagger UI)
- ✅ Nginx successfully proxies to FastAPI
- ✅ React page contains application code (not 502 error)

**From Local Machine:**
```bash
# Replace 16.192.3.43 with your actual domain or EC2 IP
curl -s http://16.192.3.43/api/docs | head -20
curl -s http://16.192.3.43/ | grep -i "react\|next"
```

**Action Items:**
```
□ API docs page loads without errors
□ Nginx routing works (requests reach correct upstream)
□ React app serves from root (/)
□ API serves from /api (with stripped prefix)
□ No 502 Bad Gateway errors
□ CORS headers present in responses
```

### 5.4 Health Check Tests

**Test MongoDB:**
```bash
docker exec mongodb mongosh --username $MONGO_USERNAME --password $MONGO_PASSWORD --authenticationDatabase admin --eval "db.adminCommand('ping')"

# Expected: { ok: 1 }
```

**Test FastAPI Health (when endpoint exists):**
```bash
# If /health endpoint exists
curl http://localhost:8000/health

# Otherwise check logs
docker logs api | grep -i "error\|started"
```

**Test Uptime Kuma:**
```bash
curl -s http://localhost:8080 | grep -i "uptime" | head -3
```

**Action Items:**
```
□ MongoDB responds to ping
□ FastAPI startup completes without errors
□ All services respond to health checks
□ Logs show normal operation (no error loops)
```

---

## Phase 6: Database & Authentication Tests

### 6.1 MongoDB Initialization & Collections

**Verify Database Created:**
```bash
docker exec mongodb mongosh --username $MONGO_USERNAME --password $MONGO_PASSWORD --authenticationDatabase admin --eval "db.listDatabases()"

# Should include managia_prod (or whatever $MONGO_DB is)
```

**Create Initial Collections (if needed):**
```bash
# If app uses auto-migration, no action needed
# If manual setup required:
docker exec mongodb mongosh --username $MONGO_USERNAME --password $MONGO_PASSWORD $MONGO_DB --eval "db.createCollection('users')"
```

**Action Items:**
```
□ Verify $MONGO_DATABASE exists
□ If app includes migration scripts: run them (docker exec fastapi python scripts/init_db.py)
□ Create indexes for common queries (document in ops guide)
□ Verify no "collection not found" errors in API logs
```

### 6.2 Superadmin Account Creation

**If app has init script:**
```bash
docker exec -it api python scripts/create_superadmin.py
```

**Expected Output:**
```
✓ Superadmin created: admin@your-domain.com
```

**If manual:**
```bash
docker exec -it api python -c "
from app.crud.users import create_user
from app.schemas.user import UserCreate
user = UserCreate(email='admin@your-domain.com', password='<PASSWORD>', role='superadmin')
# ... create logic
"
```

**Test Login:**
```bash
curl -X POST http://localhost/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@your-domain.com","password":"<PASSWORD>"}'

# Expected: JWT token in response
```

**Action Items:**
```
□ Superadmin account created successfully
□ Login returns valid JWT token
□ Token can be used in subsequent requests
□ Role is correctly set to "superadmin"
```

---

## Phase 7: HTTPS & SSL Setup (If Required)

### 7.1 SSL Certificate Options

**Option A: Let's Encrypt (Recommended for Public Domain)**
```bash
# Install certbot
sudo apt-get install certbot python3-certbot-nginx

# Generate certificate (stop docker-compose first)
sudo certbot certonly --standalone -d your-domain.com -d www.your-domain.com

# Certificates stored in: /etc/letsencrypt/live/your-domain.com/
```

**Option B: Self-Signed (Development/Testing)**
```bash
sudo openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout /etc/nginx/certs/selfsigned.key \
  -out /etc/nginx/certs/selfsigned.crt
```

### 7.2 Update Nginx Config

**File: `nginx/conf.d/default.conf`**

```nginx
server {
    listen 443 ssl http2;
    server_name your-domain.com www.your-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    # ... rest of config
}

# Redirect HTTP to HTTPS
server {
    listen 80;
    server_name your-domain.com www.your-domain.com;
    return 301 https://$server_name$request_uri;
}
```

### 7.3 Update Docker Compose Volumes

**File: `docker-compose.yml`**

```yaml
nginx:
  volumes:
    - ./nginx/nginx.conf:/etc/nginx/nginx.conf
    - ./nginx/conf.d/default.conf:/etc/nginx/conf.d/default.conf
    - /etc/letsencrypt:/etc/nginx/certificates:ro
```

### 7.4 Update Config for HTTPS

**File: `fastApiProject/.env`**

```
HTTPS_ENABLED=true
FRONTEND_BASE_URL=https://your-domain.com
ALLOWED_ORIGINS=https://your-domain.com,https://www.your-domain.com
```

**Action Items:**
```
□ Obtain SSL certificate (Let's Encrypt or self-signed)
□ Update Nginx config with SSL paths
□ Update docker-compose.yml to mount certs
□ Update .env: HTTPS_ENABLED=true
□ Restart services: docker-compose down && docker-compose up -d
□ Test HTTPS: curl https://your-domain.com/api/docs
□ Verify no mixed-content warnings in browser
□ Set up certificate renewal (Let's Encrypt certbot auto-renew)
```

---

## Phase 8: Monitoring & Logging

### 8.1 Container Logs

**View Live Logs:**
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f api
docker-compose logs -f mongodb

# Last 100 lines
docker-compose logs --tail=100 api
```

**Log Location on Disk:**
```bash
# Docker stores logs in json-file format
ls /var/lib/docker/containers/*/
docker inspect api | grep -i '"LogPath"'
```

**Archival:**
```bash
# Logs rotate (max-size: 10m per compose config)
# Older logs compressed automatically
```

**Action Items:**
```
□ Set up centralized logging (ELK, Datadog, CloudWatch if desired)
□ Create log aggregation alerts for errors
□ Document log locations for troubleshooting
□ Set up log rotation if not using docker-compose limits
□ Monitor for "ERROR", "CRITICAL" patterns
```

### 8.2 Health Checks & Alerts

**Uptime Kuma (Already Running on Port 8080)**

```bash
# Access at http://EC2_IP:8080
# Set up monitors for:
# - http://localhost/api/docs (FastAPI health)
# - http://localhost/ (React app)
# - http://localhost:27017 (MongoDB)
```

**CloudWatch Alerts (AWS):**
```bash
# Set up alarms:
# - CPU > 80% for 5 minutes
# - Memory > 85% for 10 minutes
# - Network errors > threshold
# - Disk usage > 90%
```

**Action Items:**
```
□ Configure Uptime Kuma monitors and notification channels
□ Set up AWS CloudWatch alarms (or equivalent monitoring)
□ Configure Slack/email alerts for critical events
□ Test alert delivery (intentionally trigger alert)
□ Document runbook for common alert responses
```

### 8.3 Performance Monitoring

**Check Resource Usage:**
```bash
docker stats --no-stream

# Expected (rough):
# MongoDB: 200-500MB
# FastAPI: 100-300MB
# React: 50-150MB
# Nginx: 10-50MB
```

**If Memory Pressure:**
```yaml
# Update docker-compose.yml
services:
  api:
    deploy:
      resources:
        limits:
          memory: 2G
        reservations:
          memory: 1G
```

**Action Items:**
```
□ Baseline resource usage during quiet hours
□ Baseline resource usage during peak hours
□ Set thresholds for scaling alerts (if auto-scaling desired)
□ Monitor database query performance
□ Document performance expectations
```

---

## Phase 9: Backups & Disaster Recovery

### 9.1 MongoDB Backup Strategy

**Daily Backup Script (`~/backup-mongo.sh`):**

```bash
#!/bin/bash
BACKUP_DIR="/backups/mongodb"
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
BACKUP_FILE="$BACKUP_DIR/mongo-backup-$TIMESTAMP.tar.gz"

mkdir -p $BACKUP_DIR

# Dump database
docker exec mongodb mongodump --username $MONGO_USERNAME \
  --password $MONGO_PASSWORD --authenticationDatabase admin \
  --archive=$BACKUP_FILE --gzip

# Keep only last 30 days
find $BACKUP_DIR -name "mongo-backup-*.tar.gz" -mtime +30 -delete

echo "✓ Backup created: $BACKUP_FILE"
```

**Automated Daily Backup (Cron):**
```bash
# Add to crontab
crontab -e

# Run daily at 2 AM
0 2 * * * /home/ubuntu/backup-mongo.sh >> /var/log/mongo-backup.log 2>&1
```

**Restore from Backup:**
```bash
# Extract backup
docker exec mongodb mongorestore --archive=/path/to/backup.tar.gz \
  --username $MONGO_USERNAME --password $MONGO_PASSWORD \
  --authenticationDatabase admin --gzip
```

**Action Items:**
```
□ Create backup script with proper error handling
□ Test backup process (create and verify)
□ Test restore process on separate database
□ Configure cron job for automated backups
□ Store backups on separate storage (S3, EBS snapshot, NFS)
□ Document RPO (Recovery Point Objective): 24 hours
□ Document RTO (Recovery Time Objective): 1 hour
□ Set up alerts if backup fails
```

### 9.2 Application State Backups

**Docker Images:**
```bash
# Tag and push images to registry
docker tag api:latest myregistry/api:prod-$(date +%Y%m%d)
docker push myregistry/api:prod-$(date +%Y%m%d)
```

**docker-compose Configuration:**
```bash
# Version control (already in git, but backup for safety)
git tag prod-backup-$(date +%Y%m%d)
git push origin prod-backup-$(date +%Y%m%d)
```

**Action Items:**
```
□ Push built images to Docker registry (Docker Hub, ECR, etc.)
□ Tag with version/date for easy rollback
□ Store docker-compose configs in git with version tags
□ Document rollback procedure (how to restore old image)
□ Test rollback process quarterly
```

### 9.3 Disaster Recovery Runbook

**Loss of MongoDB Data:**
```bash
# 1. Stop application
docker-compose down

# 2. Restore from backup
docker-compose up -d mongodb
docker exec mongodb mongorestore --archive=/backups/mongodb/latest.tar.gz \
  --username $MONGO_USERNAME --password $MONGO_PASSWORD \
  --authenticationDatabase admin --gzip --drop

# 3. Restart application
docker-compose up -d
```

**Loss of Docker Image:**
```bash
# 1. Rebuild from source
docker-compose build --no-cache

# 2. Or pull from registry
docker pull myregistry/api:prod-backup-20260609
docker tag myregistry/api:prod-backup-20260609 api:latest

# 3. Restart
docker-compose up -d
```

**Full EC2 Loss:**
```bash
# 1. Launch new EC2 with saved image (if available)
# 2. Clone repo
# 3. Restore .env from secure storage (AWS Secrets Manager, vault)
# 4. Restore MongoDB backup from S3
# 5. docker-compose up
```

**Action Items:**
```
□ Document each runbook with exact commands
□ Create checklist for emergency procedures
□ Assign responsibility (on-call person)
□ Practice disaster recovery quarterly (fire drill)
□ Communicate RTO/RPO to stakeholders
```

---

## Phase 10: Production Hardening & Security

### 10.1 Network Isolation

**Internal Docker Networks (Already Configured):**
```yaml
networks:
  backend-network:    # MongoDB ↔ FastAPI
  frontend-network:   # Nginx ↔ React ↔ FastAPI (outbound)
```

**Verification:**
```bash
docker network ls
docker network inspect frontend-network
docker network inspect backend-network
```

**Action Items:**
```
□ Verify networks are created and services connected
□ Confirm MongoDB not exposed to frontend network
□ Confirm React cannot directly access MongoDB
□ All inter-service communication goes through Nginx/FastAPI
```

### 10.2 Container Security

**Remove Build Tools:**
```dockerfile
# In Dockerfileapi, cleanup:
RUN apt-get remove build-essential python3-dev -y && \
    apt-get clean && rm -rf /var/lib/apt/lists/*
```

**Non-Root User:**
```dockerfile
# Create unprivileged user
RUN useradd -m -u 1000 appuser
USER appuser
```

**Action Items:**
```
□ Rebuild images with security hardening
□ Run containers as non-root user
□ Disable unnecessary capabilities
□ Use distroless base images if possible (for frontend)
□ Scan images for vulnerabilities (trivy, grype)
```

### 10.3 Secrets Management

**Never Commit Secrets:**
```bash
# Verify .env not in git
git log --all -- fastApiProject/.env
git status | grep ".env"

# Check .gitignore
grep "fastApiProject/.env" .gitignore
```

**Store Secrets in AWS Secrets Manager (Optional, Advanced):**
```bash
# Instead of .env file, fetch from Secrets Manager
aws secretsmanager get-secret-value --secret-id prod/app/env --query SecretString
```

**Action Items:**
```
□ Confirm .env in .gitignore and not committed
□ Store .env copy in secure vault (1Password, Bitwarden, etc.)
□ Rotate credentials quarterly
□ Audit who has access to production .env
□ Implement secrets rotation for API keys
```

### 10.4 Access Control

**SSH Key Management:**
```bash
# Limit SSH to specific users
# Disable password auth
sudo nano /etc/ssh/sshd_config
# Set: PasswordAuthentication no
# Set: PermitRootLogin no
sudo systemctl restart sshd
```

**IAM Best Practices:**
```bash
# For EC2 SSH deployment (GitHub Actions):
# Use dedicated deploy key (not personal key)
# Limit key permissions to specific repository
```

**Action Items:**
```
□ Disable SSH password authentication
□ Limit SSH to known IPs (via security group)
□ Rotate SSH keys regularly
□ Use separate deploy keys for CI/CD
□ Audit EC2 IAM permissions (minimal needed)
□ Enable CloudTrail for audit logging
```

---

## Phase 11: Final Validation Checklist

### 11.1 Pre-Go-Live Checklist

```
INFRASTRUCTURE:
□ EC2 instance running and accessible
□ Security group rules correct (80, 443, 8080 open)
□ Sufficient disk space (>100GB)
□ Docker & docker-compose working
□ GitHub SSH key configured

DEPLOYMENT:
□ Prod branch exists and pushed to GitHub
□ Repository cloned on EC2
□ .env file created with all real values
□ All secrets are strong (16+ chars with mixed case/numbers/symbols)
□ No real secrets in git history

CONFIGURATION:
□ APP_ENV=prod in .env
□ HTTPS_ENABLED=true (if using SSL)
□ Domain names correct in FRONTEND_BASE_URL, ALLOWED_ORIGINS
□ MongoDB credentials set (username, password, host)
□ API keys valid (OPENAI, EDEN, etc.)
□ AWS SES credentials working

SERVICES:
□ docker-compose up -d succeeds
□ All containers reach "Up" state
□ No containers crash looping
□ MongoDB health check passes
□ API docs page loads
□ React app serves

CONNECTIVITY:
□ API accessible at http://EC2_IP/api/docs
□ React accessible at http://EC2_IP/
□ All three upstream services reachable through Nginx
□ No 502 errors

AUTHENTICATION:
□ Superadmin account created
□ Login successful (JWT token returned)
□ Cookies set with correct flags (Secure, SameSite=none)

MONITORING:
□ Uptime Kuma accessible at EC2_IP:8080
□ CloudWatch alarms configured
□ Log aggregation working
□ Backup script ready and tested

SECURITY:
□ .env not committed
□ SSH key rotated
□ SSL certificate installed (if HTTPS)
□ Nginx redirect HTTP→HTTPS configured
□ No test credentials in production
```

### 11.2 Production Cutover

**DNS Update (When Ready):**
```bash
# Update DNS A record to point to EC2 public IP
# Wait for TTL to expire (typically 5-30 minutes)
# Verify: nslookup your-domain.com
```

**Monitor First 24 Hours:**
```bash
# Frequent checks:
docker-compose ps
docker-compose logs -f
# Check error rates, response times
```

**Action Items:**
```
□ Notify stakeholders of go-live
□ Prepare rollback procedure (go back to old infra)
□ Have on-call person available 24/7 for first week
□ Monitor logs and metrics continuously
□ Document any issues and fixes
```

---

## Phase 12: Post-Deployment Operations

### 12.1 Monitoring & Maintenance

**Weekly:**
- Check logs for errors
- Verify backups completed
- Review performance metrics

**Monthly:**
- Update Docker images (security patches)
- Review and rotate credentials
- Audit access logs
- Test disaster recovery procedure

**Quarterly:**
- Full backup restore test
- Security audit (open ports, IAM permissions)
- Performance review
- Disaster recovery drill

### 12.2 Scaling Considerations

**If Traffic Increases:**
```bash
# Monitor:
docker stats

# Scale MongoDB memory if needed:
docker-compose down
# Edit docker-compose.yml limits
docker-compose up -d

# Or use AWS Auto Scaling (advanced)
```

**Action Items:**
```
□ Document performance baselines
□ Set thresholds for scaling decisions
□ Plan for database connection pool limits
□ Consider CDN for static assets (React)
□ Plan for read replicas if needed (MongoDB)
```

---

## Troubleshooting Reference

### Common Issues & Solutions

| Issue | Symptom | Solution |
|-------|---------|----------|
| Port in use | `docker-compose up` fails with port error | `sudo lsof -i :80` then kill process |
| MongoDB won't start | Container exits with code 1 | Check `/data/mongo` permissions and disk space |
| CORS errors | Browser blocks API calls | Verify ALLOWED_ORIGINS in .env matches request origin |
| Nginx 502 | Cannot reach backend | Check docker networks, verify fastapi container running |
| OutOfMemory | Container killed suddenly | Check memory limits, increase if needed |
| Slow API | Response times > 5s | Check MongoDB query performance, add indexes |
| SSL cert error | HTTPS shows untrusted cert | Regenerate Let's Encrypt cert or use correct self-signed |
| Git clone fails | Permission denied | Ensure SSH key on EC2 has GitHub access |

---

## Contacts & References

**AWS EC2 Documentation:**
- https://docs.aws.amazon.com/ec2/

**Docker Documentation:**
- https://docs.docker.com/compose/

**Let's Encrypt:**
- https://certbot.eff.org/

**MongoDB Documentation:**
- https://docs.mongodb.com/manual/

**Application Setup Guide:**
- See: `ENV-SWITCHING.md`
- See: `CONTRIBUTING.md`

---

**Version:** 1.0
**Last Updated:** 2026-06-09
**Status:** DRAFT (Ready for first deployment)
