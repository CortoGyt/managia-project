# Domain + SSL Configuration Guide

## Current Status

- **Deployment**: HTTP-only on IP address `16.192.3.43`
- **Reason**: No domain currently registered
- **When ready**: This guide shows how to migrate to HTTPS with a domain

---

## Step 1: Prerequisites

Before configuring domain + SSL, you'll need:

1. ✅ **Domain name** (e.g., `app.yourdomain.com`)
2. ✅ **SSL certificate**
   - Option A: Free with Let's Encrypt (recommended)
   - Option B: Purchased SSL certificate
3. ✅ **DNS records** pointing to EC2 IP `16.192.3.43`
4. ✅ **Email address** for Let's Encrypt (if using free certs)

---

## Step 2: Register Domain & Point DNS

### Example with Route53 (AWS)

```bash
# In AWS Route53, create an A record:
Name:  app.yourdomain.com
Type:  A
Value: 16.192.3.43
TTL:   300 (or higher)
```

### Example with other providers (GoDaddy, Namecheap, etc.)

```
A Record:
Hostname: app.yourdomain.com
Points to: 16.192.3.43
```

**Wait for DNS propagation (5-30 minutes):**

```bash
# On EC2, verify DNS is working:
nslookup app.yourdomain.com
# Should return: 16.192.3.43
```

---

## Step 3: Update Application Configuration

### 3a. SSH to EC2 and update .env

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

cd ~/managia-project

# Edit .env with your domain
nano fastApiProject/.env
```

### 3b. Update These Values in .env

```ini
# Change FROM:
FRONTEND_BASE_URL=http://16.192.3.43
ALLOWED_ORIGINS=http://16.192.3.43

# Change TO:
FRONTEND_BASE_URL=https://app.yourdomain.com
ALLOWED_ORIGINS=https://app.yourdomain.com,https://www.app.yourdomain.com

# Change FROM:
APP_ENV=prod

# Keep AS IS (no change needed - HTTPS_ENABLED will auto-derive):
# HTTPS_ENABLED is auto-derived from APP_ENV=prod
```

---

## Step 4: Set Up SSL Certificate

### Option A: Let's Encrypt (Free & Recommended)

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

# Install Certbot
sudo apt update
sudo apt install -y certbot python3-certbot-nginx

# Stop nginx temporarily
docker exec nginx nginx -s stop
sleep 2

# Generate certificate
sudo certbot certonly --standalone \
  -d app.yourdomain.com \
  -d www.app.yourdomain.com \
  --email your-email@example.com \
  --agree-tos \
  --non-interactive

# Certificates will be at:
# /etc/letsencrypt/live/app.yourdomain.com/

# Copy to docker volume (where nginx can access):
sudo cp /etc/letsencrypt/live/app.yourdomain.com/fullchain.pem ~/managia-project/certificates/
sudo cp /etc/letsencrypt/live/app.yourdomain.com/privkey.pem ~/managia-project/certificates/
sudo chown ubuntu:ubuntu ~/managia-project/certificates/*.pem
```

### Option B: Existing SSL Certificate

If you have a purchased certificate:

```bash
# Copy files to EC2
scp -i ~/.ssh/managia-ec2.pem \
  /path/to/certificate.crt \
  ubuntu@16.192.3.43:~/managia-project/certificates/fullchain.pem

scp -i ~/.ssh/managia-ec2.pem \
  /path/to/private.key \
  ubuntu@16.192.3.43:~/managia-project/certificates/privkey.pem
```

---

## Step 5: Configure Nginx for HTTPS

Update Nginx config on EC2:

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

cd ~/managia-project

# Edit nginx configuration
nano nginx/conf.d/default.conf
```

**Replace with this config:**

```nginx
upstream fastapi {
    server fastapi:8000;
}

server {
    listen 80;
    listen [::]:80;
    server_name app.yourdomain.com www.app.yourdomain.com;

    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name app.yourdomain.com www.app.yourdomain.com;

    # SSL Certificates
    ssl_certificate /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;

    # SSL Configuration (recommended)
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;

    # Security Headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;

    # API Routes
    location /api/ {
        proxy_pass http://fastapi;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
    }

    # Frontend Routes
    location / {
        proxy_pass http://react:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Uptime Kuma
    location /uptime {
        proxy_pass http://uptime-kuma:3001;
        proxy_set_header Host $host;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}

server {
    listen 8080;
    listen [::]:8080;
    location /uptime {
        proxy_pass http://uptime-kuma:3001;
    }
}
```

---

## Step 6: Mount SSL Certificates in Docker

Update `docker-compose.yml`:

```yaml
services:
  nginx:
    image: nginx:latest
    container_name: nginx
    ports:
      - "80:80"
      - "443:443"
      - "8080:8080"
    volumes:
      - ./nginx/conf.d:/etc/nginx/conf.d:ro
      - ./certificates:/etc/nginx/certs:ro  # ← Add this line
    depends_on:
      - fastapi
      - react
    networks:
      - backend-network
      - frontend-network
```

---

## Step 7: Restart Containers

```bash
cd ~/managia-project

# Verify config changes
docker-compose config | grep -A 20 "volumes:"

# Restart nginx with new config
docker-compose restart nginx

# Wait for startup
sleep 3

# Check logs
docker logs nginx | tail -10

# Test HTTPS
curl -I https://app.yourdomain.com/api/health
# Should return: HTTP/2 200
```

---

## Step 8: Verify SSL Certificate

```bash
# Check certificate details
openssl s_client -connect app.yourdomain.com:443

# Or use online tools
https://www.ssllabs.com/ssltest/analyze.html?d=app.yourdomain.com
```

---

## Step 9: Update Local Development

On your local machine:

```bash
cd ~/AI-Education-Suite

# Update dev environment back to localhost
./switch-env.sh dev

# Or manually update FRONTEND_BASE_URL in .env.dev
nano fastApiProject/.env.dev
# FRONTEND_BASE_URL=http://localhost:3000 (for local dev)
```

---

## Step 10: Auto-Renewal (Let's Encrypt Only)

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

# Check renewal status
sudo certbot renew --dry-run

# Certbot auto-renewal should be enabled by default
# Verify:
sudo systemctl list-timers | grep certbot
```

---

## SSL Certificate Renewal Process

### Automatic (recommended)

Let's Encrypt certificates renew automatically 30 days before expiry:

```bash
# Monitor renewal logs
sudo journalctl -u certbot -f

# Check next renewal date
sudo certbot certificates
```

### Manual Renewal

```bash
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

# Renew all certificates
sudo certbot renew

# Copy updated certs to docker volume
sudo cp /etc/letsencrypt/live/app.yourdomain.com/fullchain.pem ~/managia-project/certificates/
sudo cp /etc/letsencrypt/live/app.yourdomain.com/privkey.pem ~/managia-project/certificates/
sudo chown ubuntu:ubuntu ~/managia-project/certificates/*.pem

# Restart nginx
docker-compose -f docker-compose.yml restart nginx
```

---

## Troubleshooting

### 502 Bad Gateway with HTTPS

```bash
# Check nginx config
docker exec nginx nginx -t

# View nginx error logs
docker logs nginx | grep error

# Verify upstream is reachable
docker exec nginx curl http://fastapi:8000/api/health
```

### Certificate Not Found

```bash
# Check certificate volume mount
docker inspect nginx | grep -A 5 "Mounts"

# Verify files exist in container
docker exec nginx ls -la /etc/nginx/certs/
```

### SSL Handshake Failure

```bash
# Check OpenSSL version
openssl version

# Test certificate
openssl x509 -in ~/managia-project/certificates/fullchain.pem -text -noout
```

### DNS Not Resolving

```bash
# Flush DNS cache and retry
nslookup app.yourdomain.com
dig app.yourdomain.com
```

---

## Checklist for Going Live with Domain+SSL

- [ ] Domain name registered
- [ ] DNS A record pointing to 16.192.3.43
- [ ] DNS propagated (verified with `nslookup`)
- [ ] SSL certificate obtained (Let's Encrypt or purchased)
- [ ] `.env` updated with domain name and HTTPS URLs
- [ ] Nginx config updated with SSL certificates and HTTPS ports
- [ ] `docker-compose.yml` volumes mounted for certificates
- [ ] Containers restarted with new config
- [ ] HTTPS works: `curl https://app.yourdomain.com/api/health`
- [ ] Auto-renewal configured (for Let's Encrypt)
- [ ] Local `.env.dev` reverted to localhost URLs
- [ ] CI/CD pipeline updated if needed

---

## Quick Reference Commands

```bash
# SSH to production
ssh -i ~/.ssh/managia-ec2.pem ubuntu@16.192.3.43

# Test HTTPS endpoint
curl -I https://app.yourdomain.com/api/health

# Check certificate expiry
echo | openssl s_client -servername app.yourdomain.com -connect app.yourdomain.com:443 2>/dev/null | openssl x509 -noout -dates

# Monitor logs
docker logs -f nginx

# Reload nginx (no downtime)
docker exec nginx nginx -s reload

# Full restart
docker-compose restart nginx
```

---

## Resources

- **Let's Encrypt**: https://letsencrypt.org/
- **Certbot**: https://certbot.eff.org/
- **Nginx SSL**: https://nginx.org/en/docs/http/ngx_http_ssl_module.html
- **Mozilla SSL Config**: https://ssl-config.mozilla.org/

---

**Status**: Ready to deploy with domain + SSL when available
**Last Updated**: June 9, 2026
