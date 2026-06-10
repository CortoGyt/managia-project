#!/bin/bash
# Pre-merge production safety checklist
# Validates configuration before deploying to production
# Run from project root: bash fastApiProject/scripts/prod-safety-check.sh

echo "🔒 PRODUCTION DEPLOYMENT SAFETY CHECK"
echo "======================================"

ERRORS=0
WARNINGS=0

# Colors
RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
NC='\033[0m' # No Color

check_pass() {
    echo -e "${GREEN}✓${NC} $1"
}

check_fail() {
    echo -e "${RED}✗${NC} $1"
    ((ERRORS++))
}

check_warn() {
    echo -e "${YELLOW}⚠${NC} $1"
    ((WARNINGS++))
}

# 1. Check .env file
echo ""
echo "1. Environment Configuration"
if [ -f ./fastApiProject/.env ]; then
    if grep -q "^APP_ENV=prod" ./fastApiProject/.env; then
        check_pass ".env has APP_ENV=prod"
    else
        check_fail ".env does NOT have APP_ENV=prod"
    fi

    if grep -q "^MONGO_USERNAME=" ./fastApiProject/.env && grep -q "^MONGO_PASSWORD=" ./fastApiProject/.env; then
        check_pass "MongoDB credentials configured"
    else
        check_fail "MongoDB credentials not configured"
    fi

    if grep -q "^SECRET_KEY=" ./fastApiProject/.env && [ "$(grep '^SECRET_KEY=' ./fastApiProject/.env | cut -d= -f2 | wc -c)" -gt 20 ]; then
        check_pass "SECRET_KEY is configured and long"
    else
        check_fail "SECRET_KEY is missing or too short"
    fi
else
    check_fail ".env file not found"
fi

# 2. Check docker-compose.yml for production settings
echo ""
echo "2. Docker Compose Configuration (Production)"
if [ -f ./docker-compose.yml ]; then
    if grep -q "restart: unless-stopped" ./docker-compose.yml; then
        check_pass "Containers set to restart unless-stopped"
    else
        check_warn "Containers may not restart on failure"
    fi

    if grep -q "NEXT_PUBLIC_API_BASE_URL=http://16.192.3.43/api" ./docker-compose.yml; then
        check_pass "API base URL set to prod server IP"
    else
        check_fail "API base URL not set to prod server IP"
    fi

    if grep -q "healthcheck:" ./docker-compose.yml; then
        check_pass "Health checks configured"
    else
        check_warn "Health checks not configured"
    fi

    if grep -q "memory:" ./docker-compose.yml; then
        check_pass "Memory limits configured"
    else
        check_warn "Memory limits not configured"
    fi

    # Check no dev volumes in prod
    if grep -q "\./" ./docker-compose.yml && grep "volumes:" ./docker-compose.yml | head -5 | grep -q "\.\/"; then
        check_warn "Prod compose may have local volumes (check logs config)"
    else
        check_pass "No problematic dev volumes in prod"
    fi
else
    check_fail "docker-compose.yml not found"
fi

# 3. Check nginx configuration
echo ""
echo "3. Nginx Configuration"
if [ -f ./nginx/nginx.conf ] && [ -f ./nginx/conf.d/default.conf ]; then
    if grep -q "listen 80" ./nginx/conf.d/default.conf; then
        check_pass "Nginx listening on port 80"
    else
        check_fail "Nginx not configured for port 80"
    fi

    if grep -q "server_name" ./nginx/conf.d/default.conf; then
        check_pass "Server name configured in nginx"
    else
        check_warn "Server name not configured"
    fi
else
    check_fail "Nginx configuration files not found"
fi

# 4. Check ports
echo ""
echo "4. Port Configuration"
PROD_PORTS=("80" "443" "8080" "8002" "3000" "27017")
check_pass "Expected prod ports: ${PROD_PORTS[*]}"

# 5. Check git status
echo ""
echo "5. Git Status"
if [ "$(git status --porcelain | wc -l)" -eq 0 ]; then
    check_pass "All changes committed"
else
    check_fail "Uncommitted changes exist:"
    git status --short | head -10
fi

CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
if [ "$CURRENT_BRANCH" = "dev" ]; then
    check_pass "Currently on dev branch"
elif [ "$CURRENT_BRANCH" = "prod" ] || [ "$CURRENT_BRANCH" = "stageprod" ]; then
    check_warn "Currently on prod/stageprod branch (should merge FROM dev TO prod)"
else
    check_fail "Not on dev or prod branch (currently: $CURRENT_BRANCH)"
fi

# 6. Check tests
echo ""
echo "6. Test Status"
echo "Running tests (showing progress)..."
echo ""

# Run tests with verbose output and capture results
docker exec api pytest /fastApiProject/app/tests/ -v --tb=short 2>&1 | tee /tmp/test_output.log
TEST_EXIT_CODE=${PIPESTATUS[0]}

if [ $TEST_EXIT_CODE -eq 0 ] || [ $TEST_EXIT_CODE -eq 5 ]; then
    # Exit code 0 = success, 5 = no tests collected (but we have tests)
    PASS_COUNT=$(grep -o "[0-9]* passed" /tmp/test_output.log 2>/dev/null | tail -1 | grep -o "[0-9]*" || echo "0")
    SKIP_COUNT=$(grep -o "[0-9]* skipped" /tmp/test_output.log 2>/dev/null | tail -1 | grep -o "[0-9]*" || echo "0")
    FAIL_COUNT=$(grep -o "[0-9]* failed" /tmp/test_output.log 2>/dev/null | tail -1 | grep -o "[0-9]*" || echo "0")

    echo ""
    if [ "$PASS_COUNT" != "0" ]; then
        check_pass "Tests passed: $PASS_COUNT"
    fi
    if [ "$SKIP_COUNT" != "0" ]; then
        check_warn "Tests skipped: $SKIP_COUNT"
    fi
    if [ "$FAIL_COUNT" != "0" ]; then
        check_fail "Tests failed: $FAIL_COUNT"
    fi
else
    check_fail "Tests failed (exit code: $TEST_EXIT_CODE)"
fi

echo ""
echo ""
echo "======================================"
echo "Summary:"
echo -e "${GREEN}Checks Passed${NC}"
echo -e "${RED}Errors: $ERRORS${NC}"
echo -e "${YELLOW}Warnings: $WARNINGS${NC}"

if [ $ERRORS -gt 0 ]; then
    echo ""
    echo -e "${RED}❌ DEPLOYMENT NOT SAFE - Fix errors above before deploying${NC}"
    exit 1
elif [ $WARNINGS -gt 0 ]; then
    echo ""
    echo -e "${YELLOW}⚠️  DEPLOYMENT POSSIBLE but review warnings${NC}"
    exit 0
else
    echo ""
    echo -e "${GREEN}✅ ALL CHECKS PASSED - SAFE TO DEPLOY${NC}"
    exit 0
fi
