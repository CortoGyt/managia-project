# Phase 12: Production Maintenance Procedures

## Overview

This document provides ongoing maintenance procedures for the production deployment on EC2 (IP: 16.192.3.43).

---

## Table of Contents

1. [Daily Checks](#daily-checks)
2. [Weekly Maintenance](#weekly-maintenance)
3. [Monthly Operations](#monthly-operations)
4. [Troubleshooting](#troubleshooting)
5. [Emergency Procedures](#emergency-procedures)
6. [Monitoring & Alerts](#monitoring--alerts)

---

## Daily Checks

### Check Container Health

**Frequency**: Once daily (morning)

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

cd ~/managia-project

# View all containers
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Image}}"

# Expected output:
# NAMES         STATUS                    IMAGE
# api           Up X minutes              managia-project-fastapi
# mongodb       Up X minutes (healthy)    mongo
# react         Up X minutes              managia-project-reactapp
# nginx         Up X minutes              nginx:latest
# uptime-kuma   Up X minutes (healthy)    louislam/uptime-kuma:1

# Alert if any container is:
# - "Restarting" (crash loop)
# - "Exited" (crashed)
# - Missing (deleted accidentally)
```

### Check API Health

```bash
# Direct check
curl http://localhost:8000/api/health

# Expected response:
# {"status":"healthy","services":{"mongodb":"connected"}}

# Via Nginx (public endpoint)
curl http://16.192.3.43/api/health

# Or with HTTPS (after domain setup):
# curl https://app.yourdomain.com/api/health
```

### Check Disk Usage

```bash
df -h

# Expected: Root should have >5GB free
# /dev/root         19G   14G  5.1G  73% /

# MongoDB volume should have space
du -sh /data/mongo
```

### Check Error Logs

```bash
# Check for recent errors in API
docker logs api 2>&1 | grep -i "error\|exception" | tail -5

# Check MongoDB logs
docker logs mongodb 2>&1 | grep -i "error\|failed" | tail -5

# Check Nginx errors
docker logs nginx 2>&1 | grep -i "error\|502\|503" | tail -5
```

---

## Weekly Maintenance

### Review Container Logs

**Frequency**: Weekly (e.g., Monday morning)

```bash
# Full API logs (last 7 days)
docker logs api --since 7d 2>&1 | tail -100

# Check for warnings/deprecation notices
docker logs api --since 7d 2>&1 | grep -i "warn\|deprecated" | head -10

# MongoDB replication status
docker logs mongodb --since 7d 2>&1 | grep -i "warning\|error" | head -10
```

### Test Database Backup

**Frequency**: Weekly

```bash
# Manual backup (to verify backup script works)
~/backups/mongo-backup.sh

# Verify backup was created
ls -lah ~/backups/mongo-daily/ | head -10

# Check backup size (should be reasonable)
du -sh ~/backups/mongo-daily/mongo_backup_*
```

### Review System Resources

```bash
# Memory usage
free -h

# Expected: Memory < 4GB used (plenty of headroom)
#              total        used        free      shared  buff/cache   available
# Mem:          7.8Gi       1.5Gi       4.2Gi     184Mi       2.2Gi       5.9Gi

# CPU usage
top -n 1 | head -15

# Expected: CPU usage low (<50%)

# Disk I/O
iostat -x 1 5
```

### Check Network Connectivity

```bash
# Verify ports are listening
netstat -tuln | grep -E "80|443|8000|8080|27017"

# Expected output:
# tcp    0  0 0.0.0.0:80      0.0.0.0:*  LISTEN
# tcp    0  0 0.0.0.0:443     0.0.0.0:*  LISTEN
# tcp    0  0 0.0.0.0:8080    0.0.0.0:*  LISTEN

# Test external connectivity
curl -I https://www.google.com
# Should return: HTTP/1.1 200 OK
```

### Review Pre-commit Hooks

```bash
# On local machine
cd ~/AI-Education-Suite

# Verify no secrets in latest commits
pre-commit run --all-files

# Review recent commits for secrets
git log --oneline -10
```

---

## Monthly Operations

### Full System Backup

**Frequency**: Monthly (1st of month or after major changes)

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

# Backup entire project directory
tar -czf ~/backups/project-backup-$(date +%Y%m%d).tar.gz ~/managia-project

# Backup docker volumes
docker run --rm -v managia-project_images:/data -v ~/backups:/backup ubuntu:latest \
  tar -czf /backup/images-volume-$(date +%Y%m%d).tar.gz -C /data .

# Verify backups
ls -lah ~/backups/*.tar.gz
```

### Update Dependencies

**Frequency**: Monthly (review for security updates)

```bash
# Check for image updates
docker images
# Note: Base images are only updated on rebuild

# To get latest versions (rebuilds all images):
cd ~/managia-project
docker-compose build --pull

# After rebuild, restart containers
docker-compose down
docker-compose up -d

# Verify all containers started
docker ps
```

### Database Optimization

**Frequency**: Monthly

```bash
# Analyze MongoDB indexes (can help with performance)
docker exec mongodb mongo managia --eval "db.collection.getIndexes()" 2>/dev/null | head -20

# Monitor slow queries (if logging enabled)
docker logs mongodb 2>&1 | grep "durationMillis" | tail -10

# Consider running analysis:
# docker exec mongodb mongo managia --eval "db.collection.stats()"
```

### Review Uptime Kuma Alerts

**Frequency**: Weekly

```bash
# Access Uptime Kuma web interface
# Browser: http://16.192.3.43:8080

# Or from CLI:
curl -s http://localhost:8080/api/status | python3 -m json.tool | head -20

# Expected: All monitors showing "Up"
```

### Rotate Logs (Optional)

**Frequency**: Monthly

```bash
# Clean up old docker logs (if taking space)
docker logs api --tail 100 > ~/logs/api-backup-$(date +%Y%m%d).log
docker logs mongodb --tail 100 > ~/logs/mongodb-backup-$(date +%Y%m%d).log

# Note: Docker logs are managed by docker-compose volumes
# Large logs are automatically rotated by docker daemon
```

---

## Quarterly Operations

### Security Audit

**Frequency**: Quarterly (Jan, Apr, Jul, Oct)

```bash
# Review firewall rules
aws ec2 describe-security-groups --group-ids <sg-id>

# Check for exposed ports
nmap -p- 16.192.3.43
# Should only show: 22 (SSH), 80 (HTTP), 443 (HTTPS), 8080 (Uptime Kuma)

# Review SSH keys
ls -la ~/.ssh/
# Ensure only authorized keys present

# Check for idle containers
docker ps -a | grep -i "exited\|created"
# Clean up if found: docker rm <container-id>

# Review cron jobs
crontab -l
# Only mongodb-backup.sh should be scheduled
```

### SSL Certificate Renewal (if using Let's Encrypt)

**Frequency**: Quarterly (or auto-renewed 30 days before expiry)

```bash
# Check certificate expiry
echo | openssl s_client -servername app.yourdomain.com -connect app.yourdomain.com:443 2>/dev/null | openssl x509 -noout -dates

# Manual renewal (if needed)
sudo certbot renew --force-renewal

# Restart nginx to load new certificate
docker-compose restart nginx
```

### Load Testing

**Frequency**: Quarterly

```bash
# Light load test (from local machine)
ab -n 1000 -c 10 http://16.192.3.43/api/health

# Expected: >95% success rate

# Using Apache Bench:
# -n 1000: Total requests
# -c 10:   Concurrent requests
```

---

## Semi-Annual Operations

### Major Version Updates

**Frequency**: Twice yearly (Jan, Jul)

```bash
# Check for new versions of key components
docker images

# Python versions (check requirements.txt compatibility)
cat fastApiProject/requirements.txt | head -20

# Node/React version
cat reactapp/package.json | grep '"version"'

# If updates available:
# 1. Update requirements.txt or package.json
# 2. Rebuild images: docker-compose build --pull
# 3. Test locally first (docker-compose -f docker-compose.local.yml)
# 4. Deploy to production
```

### Database Maintenance

**Frequency**: Semi-annual

```bash
# Full database analysis
docker exec mongodb mongo managia --eval "
  print('DB Size:', db.stats().dataSize);
  print('Collections:', db.getCollectionNames().length);
  print('Indexes:', Object.keys(db.getCollectionIndexes()));
"

# Compact database (if needed for optimization)
docker exec mongodb mongo managia --eval "db.runCommand('compact')"

# Verify backup integrity
tar -tzf ~/backups/mongo_backup_*.tar.gz | head -20
```

---

## Annual Operations

### Full Disaster Recovery Test

**Frequency**: Annually

```bash
# 1. Backup current production data
~/backups/mongo-backup.sh

# 2. Test restore process on staging
# (If you have staging environment)

# 3. Document any issues found

# 4. Update disaster recovery procedures
```

### Infrastructure Review

**Frequency**: Annually

```bash
# Check EC2 instance metrics
# AWS Console → EC2 → Monitoring

# Review costs
aws ec2 describe-instances --instance-ids <instance-id> --query 'Reservations[].Instances[].InstanceType'

# Consider if instance type is still optimal for workload
# Current: t3.medium (~$30/month)

# Check for unused volumes/snapshots
aws ec2 describe-volumes --filters "Name=status,Values=available"
```

### Code & Dependencies Audit

**Frequency**: Annually

```bash
# Check for outdated dependencies
pip list --outdated | head -20

# Security scan for known vulnerabilities
npm audit (if Node packages used)
pip-audit (for Python packages)

# Review pre-commit hooks
cat .pre-commit-config.yaml

# Update if new versions available
pre-commit autoupdate
```

---

## Troubleshooting

### Container Keeps Restarting

**Symptoms**: `docker ps` shows "Restarting"

```bash
# Check logs to find issue
docker logs <container-name>

# Common causes:
# 1. Port already in use
docker ps | grep -E "80|8000|27017"

# 2. Volume mount failed
docker inspect <container-name> | grep -A 10 "Mounts"

# 3. Configuration error
# - Check .env file is valid
# - Verify all required environment variables are set

# Solution: Check logs, fix issue, restart
docker-compose restart <service-name>
```

### API Returning 502 Bad Gateway

**Symptoms**: `curl http://localhost/api/health` returns HTML 502 error

```bash
# Check if FastAPI is running
docker ps | grep api
# Should show "Up" status

# Check API logs
docker logs api | tail -30

# Test API directly (not via Nginx)
docker exec api curl -s http://localhost:8000/api/health

# Common causes:
# 1. API crashed - check logs
# 2. Port mismatch - should be 8000
# 3. MongoDB not connected - check mongodb logs
docker logs mongodb | tail -10

# Solution:
# If needed, rebuild API
docker-compose build fastapi
docker-compose restart fastapi
```

### MongoDB Connection Failed

**Symptoms**: Logs show "MongoDB connection failed" or API health shows "disconnected"

```bash
# Check MongoDB is running
docker ps | grep mongodb

# Check MongoDB logs
docker logs mongodb | tail -30

# Test MongoDB connection from API container
docker exec api mongo mongodb://isen:supersecur@mongodb:27017/managia --eval "db.adminCommand('ping')"  # pragma: allowlist secret

# Verify credentials in .env
grep "MONGO_" fastApiProject/.env

# Restart MongoDB
docker-compose restart mongodb
```

### Disk Space Running Out

**Symptoms**: `df -h` shows <2GB free or errors about disk space

```bash
# Find large files/directories
du -sh /* | sort -rh | head -10

# Check MongoDB data size
du -sh /data/mongo

# Clean up old backups
find ~/backups -type d -name "mongo_backup_*" -mtime +30 -exec rm -rf {} \;

# Clean up Docker system
docker system prune -a --volumes

# If still full, check logs
du -sh /var/lib/docker/containers/*/

# Emergency: Stop containers and clean
docker-compose down -v
# WARNING: This deletes volumes!
```

### High CPU or Memory Usage

**Symptoms**: `top` shows >70% CPU or `free` shows <1GB available

```bash
# Identify consuming process
top -b -n 1 | head -20

# Limit Docker memory (if needed)
# Edit docker-compose.yml:
# services:
#   mongodb:
#     mem_limit: 2g
#   fastapi:
#     mem_limit: 1g

# Restart with limits
docker-compose restart

# Or optimize MongoDB
docker exec mongodb mongo managia --eval "db.collection.deleteMany({createdAt: {$lt: ISODate('2025-01-01')}})"
```

---

## Emergency Procedures

### Service Down - Quick Recovery

```bash
# 1. Check what's down
docker ps

# 2. Restart all services
docker-compose restart

# 3. Wait 30 seconds for startup
sleep 30

# 4. Verify health
curl http://localhost/api/health

# 5. If still down, check logs
docker-compose logs --tail 50
```

### Data Corruption - Restore from Backup

```bash
# 1. Stop containers to prevent further writes
docker-compose down

# 2. Find latest good backup
ls -lah ~/backups/mongo-daily/ | head -5

# 3. Restore from backup
# MongoDB backup is directory structure, restore with mongorestore:
docker run --rm -v ~/backups/mongo_backup_20260608_020000:/backup \
  -e MONGO_INITDB_ROOT_USERNAME=isen \  # pragma: allowlist secret
  -e MONGO_INITDB_ROOT_PASSWORD=supersecur \  # pragma: allowlist secret
  --network host \
  mongo:latest \
  mongorestore --uri="mongodb://isen:supersecur@localhost:27017" /backup  # pragma: allowlist secret

# 4. Restart containers
docker-compose up -d

# 5. Verify data
docker exec api curl http://localhost:8000/api/health
```

### Out of Disk Space - Emergency Cleanup

```bash
# 1. Emergency stop and cleanup (WARNING: DATA LOSS)
docker-compose down -v

# 2. Remove old backups
rm -rf ~/backups/mongo-daily/*

# 3. Remove unused Docker images
docker image prune -a

# 4. Start fresh
docker-compose up -d
```

### Suspected Security Breach

```bash
# 1. Immediately stop the app to prevent further exposure
docker-compose down

# 2. Preserve logs for investigation
docker logs api > ~/logs/api-incident-$(date +%Y%m%d-%H%M%S).log
docker logs mongodb > ~/logs/mongodb-incident-$(date +%Y%m%d-%H%M%S).log
docker logs nginx > ~/logs/nginx-incident-$(date +%Y%m%d-%H%M%S).log

# 3. Check for unauthorized access
sudo grep "sshd\|Failed" /var/log/auth.log | tail -50

# 4. Scan for modified files
sudo aide --check

# 5. If compromised:
#    - Reset all passwords in .env
#    - Regenerate SECRET_KEY
#    - Change database credentials
#    - Consider redeploying entire EC2 instance

# 6. Restart with new credentials
docker-compose up -d
```

---

## Monitoring & Alerts

### Set Up Monitoring

```bash
# Already running: Uptime Kuma
# Access: http://16.192.3.43:8080

# Add monitors for:
# 1. API health: GET http://api:8000/api/health
# 2. Website: GET http://localhost:3000
# 3. MongoDB: TCP 27017

# Configure notifications in Uptime Kuma:
# - Email alerts (via SMTP)
# - Slack integration
# - Webhook to your monitoring service
```

### Expected Response Times

- API health check: <100ms
- Homepage load: <500ms
- Login endpoint: <200ms

### Alert Thresholds

- Container crash: Alert immediately
- API response time >1s: Investigate
- Disk space <5GB: Alert
- CPU >80%: Alert
- Memory >80%: Alert
- Backup failure: Alert

---

## Maintenance Schedule Summary

| Frequency | Task | Time Required |
|-----------|------|-----------------|
| Daily | Health check, disk check, error logs | 5 min |
| Weekly | Backup test, resource review, log review | 20 min |
| Monthly | Full backup, dependency updates, DB optimization | 1 hour |
| Quarterly | Security audit, SSL renewal, load testing | 2 hours |
| Semi-Annual | Major version updates, DB maintenance | 2-4 hours |
| Annual | Disaster recovery test, infrastructure review | 4-8 hours |

---

## Maintenance Checklist

```
DAILY:
☐ Check container health: docker ps
☐ API health: curl http://localhost/api/health
☐ Disk usage: df -h
☐ Error logs: docker logs api | grep error

WEEKLY:
☐ Review container logs (7 days)
☐ Test backup: ~/backups/mongo-backup.sh
☐ System resources: free -h, top
☐ Network connectivity: curl -I https://google.com

MONTHLY:
☐ Full system backup
☐ Check for Docker image updates
☐ Database optimization
☐ Review Uptime Kuma alerts

QUARTERLY:
☐ Security audit
☐ SSL certificate check (if applicable)
☐ Load testing
☐ Dependency security scan

ANNUALLY:
☐ Disaster recovery test
☐ Infrastructure review
☐ Code audit
☐ Major version updates planning
```

---

## Support & Escalation

### When to Alert the Team

- Container crashing repeatedly
- API not responding (>30 seconds)
- Database unreachable
- Disk space critical (<2GB)
- Suspected security breach
- SSL certificate expiry <7 days

### Quick Contact List

- AWS Support: [Your AWS Account]
- Team Slack: [Channel]
- On-call rotation: [Schedule]

---

**Last Updated**: June 9, 2026
**Next Review**: September 9, 2026
**Maintained By**: DevOps Team
