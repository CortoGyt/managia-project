#!/bin/bash

# ============================================
# Environment Switcher: Single-Point Control
# Usage: ./switch-env.sh [dev|prod]
# ============================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Go to project root (two levels up from scripts/)
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$PROJECT_ROOT"

APP_ENV="${1:-}"

# Validate input
if [[ -z "$APP_ENV" ]]; then
    echo "❌ Usage: switch-env.sh [dev|prod]"
    echo ""
    echo "Current environment setup:"
    if [[ -f "fastApiProject/.env" ]]; then
        grep "^APP_ENV=" fastApiProject/.env || echo "⚠️  APP_ENV not set in .env"
    else
        echo "⚠️  No .env file found"
    fi
    exit 1
fi

if [[ "$APP_ENV" != "dev" && "$APP_ENV" != "prod" ]]; then
    echo " Invalid environment: $APP_ENV"
    echo "   Must be either 'dev' or 'prod'"
    exit 1
fi

# Check template exists
TEMPLATE_FILE="fastApiProject/.env.${APP_ENV}"
if [[ ! -f "$TEMPLATE_FILE" ]]; then
    echo "❌ Template not found: $TEMPLATE_FILE"
    echo "   Working directory: $(pwd)"
    exit 1
fi

# Copy template to .env
cp "$TEMPLATE_FILE" "fastApiProject/.env"
echo "✓ Switched to APP_ENV=$APP_ENV"

# For dev: Fix MONGO_HOST to use 'mongodb' (Docker service name) instead of localhost
if [[ "$APP_ENV" == "dev" ]]; then
    sed -i 's/^MONGO_HOST=localhost/MONGO_HOST=mongodb/' "fastApiProject/.env"
    echo "✓ Fixed MONGO_HOST for Docker: localhost → mongodb"
fi

# Show key differences
echo ""
echo "📋 Key settings for $APP_ENV environment:"
grep -E "^(APP_ENV|FRONTEND_BASE_URL|ALLOWED_ORIGINS|MONGO_HOST|HTTPS_ENABLED|NODE_ENV)" "fastApiProject/.env" | sed 's/^/   /'

echo ""
if [[ "$APP_ENV" == "prod" ]]; then
    echo "  PRODUCTION MODE ACTIVATED"
    echo "   Before running: Review and update these in fastApiProject/.env:"
    echo "   - SECRET_KEY (generate new one: openssl rand -hex 32)"
    echo "   - MONGO_USERNAME, MONGO_PASSWORD, MONGO_HOST"
    echo "   - All API keys and credentials"
    echo "   - FRONTEND_BASE_URL and ALLOWED_ORIGINS"
    echo "   - SUPERADMIN_EMAIL and SUPERADMIN_PASSWORD"
    echo ""
    echo "   Then run: docker-compose -f docker-compose.yml up"
else
    echo "✓ Development mode ready"
    echo "  Run: docker-compose -f docker-compose.test.yml up"
fi

echo ""
echo "Changes applied. Next steps:"
if [[ "$APP_ENV" == "prod" ]]; then
    echo "1. nano fastApiProject/.env  (edit all REPLACE- values)"
    echo "2. docker-compose -f docker-compose.yml up -d"
else
    echo "1. docker-compose -f docker-compose.test.yml up -d"
fi
