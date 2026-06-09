# Documentation & Process Resources

Central repository for all markdown documentation, deployment guides, and operational procedures.

---

## 📋 Deployment & Infrastructure

### [PROD-VERIFICATION-PLAN.md](PROD-VERIFICATION-PLAN.md)
Complete 12-phase production deployment verification plan. Includes:
- Phase-by-phase deployment checklist
- 40-item validation framework
- Infrastructure verification procedures
- Security & monitoring setup
- Status: **COMPLETED** ✅

### [DEPLOYMENT-IN-PROGRESS.md](DEPLOYMENT-IN-PROGRESS.md)
Real-time deployment progress tracking during active deployments.

### [ec2notes.txt](ec2notes.txt)
EC2 instance details, configuration notes, and infrastructure status.

---

## 🔧 Operational & Maintenance Guides

### [MAINTENANCE-PROCEDURES.md](MAINTENANCE-PROCEDURES.md)
Ongoing operational procedures covering:
- Daily health checks
- Weekly log reviews and backup testing
- Monthly dependency updates
- Quarterly security audits
- Semi-annual version updates
- Annual disaster recovery testing
- Troubleshooting procedures for common issues
- Emergency procedures

### [LOCAL-TESTING-GUIDE.md](LOCAL-TESTING-GUIDE.md)
Complete local development and testing reference:
- Local stack setup (Docker Compose)
- Manual API testing with curl examples
- Automated testing with pytest
- Integration & browser testing
- Security testing (CORS, cookies, secrets)
- Performance & load testing
- Debugging procedures
- Testing scenarios & checklists

### [DOMAIN-SSL-SETUP.md](DOMAIN-SSL-SETUP.md)
Step-by-step configuration for domain + SSL (when available):
- DNS setup instructions
- Environment variable updates
- SSL certificate options (Let's Encrypt or purchased)
- Nginx HTTPS configuration
- Docker volume mounting
- Certificate renewal procedures
- Full troubleshooting guide

---

## 🔐 Configuration & Security

### [ENV-SWITCHING.md](ENV-SWITCHING.md)
Environment switching procedures and automation:
- Development ↔ Production switching
- switch-env.sh script usage
- Environment template management
- Configuration safety practices

### [PRECOMMIT-SECRETS-README.md](PRECOMMIT-SECRETS-README.md)
Pre-commit hooks and secrets detection documentation:
- detect-secrets configuration
- Pre-commit hook setup
- Secret management best practices
- CI/CD integration

---

## 📝 Notes & References

### [prod&dev.MD](prod&dev.MD)
Development vs Production comparison notes and configuration differences.

---

## Quick Navigation

| Scenario | Document | Purpose |
|----------|----------|---------|
| **Deploying to production** | [PROD-VERIFICATION-PLAN.md](PROD-VERIFICATION-PLAN.md) | 40-item deployment checklist |
| **Daily operations** | [MAINTENANCE-PROCEDURES.md](MAINTENANCE-PROCEDURES.md) | Health checks, log review |
| **Testing locally** | [LOCAL-TESTING-GUIDE.md](LOCAL-TESTING-GUIDE.md) | API testing, pytest, debugging |
| **Adding a domain** | [DOMAIN-SSL-SETUP.md](DOMAIN-SSL-SETUP.md) | Domain + SSL configuration |
| **Switching environments** | [ENV-SWITCHING.md](ENV-SWITCHING.md) | Dev/prod environment switching |
| **Security setup** | [PRECOMMIT-SECRETS-README.md](PRECOMMIT-SECRETS-README.md) | Pre-commit hooks & secrets |
| **Infrastructure info** | [ec2notes.txt](ec2notes.txt) | EC2 instance details |

---

## File Organization

```
md_ressources/
├── README.md (this file)
├── PROD-VERIFICATION-PLAN.md        [Deployment]
├── DEPLOYMENT-IN-PROGRESS.md        [Deployment]
├── ec2notes.txt                     [Infrastructure]
├── MAINTENANCE-PROCEDURES.md        [Operations]
├── LOCAL-TESTING-GUIDE.md           [Operations]
├── DOMAIN-SSL-SETUP.md              [Operations]
├── ENV-SWITCHING.md                 [Configuration]
├── PRECOMMIT-SECRETS-README.md      [Security]
└── prod&dev.MD                      [Notes]
```

---

## Quick Links

| Phase | Document | Status |
|-------|----------|--------|
| 1. Planning | [PROD-VERIFICATION-PLAN.md](PROD-VERIFICATION-PLAN.md#phase-1) | ✅ Complete |
| 2. Infrastructure | [PROD-VERIFICATION-PLAN.md](PROD-VERIFICATION-PLAN.md#phase-2) | ✅ Complete |
| 3-12. Deployment & Verification | [PROD-VERIFICATION-PLAN.md](PROD-VERIFICATION-PLAN.md) | ✅ Complete |
| Daily Operations | [MAINTENANCE-PROCEDURES.md](MAINTENANCE-PROCEDURES.md#daily-checks) | 📋 Reference |
| Local Testing | [LOCAL-TESTING-GUIDE.md](LOCAL-TESTING-GUIDE.md) | 📋 Reference |
| Future: Domain Setup | [DOMAIN-SSL-SETUP.md](DOMAIN-SSL-SETUP.md) | ⏳ Ready |

---

## Production Status

```
🟢 LIVE & OPERATIONAL at http://16.192.3.43

- 5 containers running: API, MongoDB, React, Nginx, Uptime Kuma
- All 40 validation items passing
- Automated backups: Daily at 2 AM UTC
- Zero critical issues
- Uptime: Continuous since deployment
```

---

**Last Updated**: June 9, 2026
**Maintained By**: DevOps Team
**Repository**: https://github.com/[owner]/[repo]
