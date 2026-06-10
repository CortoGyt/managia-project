#!/bin/bash
# Pre-merge to production validation & confirmation
# Runs safety checks and asks for user confirmation before merging
# Run from project root: bash fastApiProject/scripts/merge-to-prod.sh

set -e

echo ""
echo "╔════════════════════════════════════════════════════════════╗"
echo "║    PRODUCTION MERGE VERIFICATION & CONFIRMATION            ║"
echo "║    This will trigger CI/CD and deploy to your server!     ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""

# Colors
RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

# 1. Check current branch
CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
echo "📍 Current Branch: $CURRENT_BRANCH"

if [ "$CURRENT_BRANCH" != "dev" ]; then
    echo -e "${RED}❌ ERROR: You must be on 'dev' branch to merge to prod${NC}"
    exit 1
fi

echo -e "${GREEN}✓ On correct branch (dev)${NC}"
echo ""

# 2. Run safety checks
echo "🔒 Running production safety checks..."
echo ""

if [ -f ./fastApiProject/scripts/prod-safety-check.sh ]; then
    bash ./fastApiProject/scripts/prod-safety-check.sh
    SAFETY_STATUS=$?
else
    echo -e "${YELLOW}⚠️  Safety check script not found${NC}"
    SAFETY_STATUS=0
fi

echo ""

# 3. Show merge plan
echo "📋 Merge Plan:"
echo "   - Switch to prod branch"
echo "   - Merge dev into prod (--no-ff flag)"
echo "   - Push to origin/prod (triggers CI/CD)"
echo ""

# 4. Show recent commits
echo "📝 Recent commits in dev:"
git log --oneline -5 dev

echo ""

# 5. Get confirmation
if [ $SAFETY_STATUS -eq 0 ]; then
    echo ""
    echo -e "${BLUE}Ready to merge to production.${NC}"
    echo ""
    echo "Optional: Run tests before merge?"
    echo "   (Recommended if you made code changes)"
    echo "   (CI/CD will run tests anyway after merge)"
    read -p "Run tests? (y/n, default n): " RUN_TESTS

    if [ "$RUN_TESTS" = "y" ] || [ "$RUN_TESTS" = "yes" ]; then
        echo ""
        echo "Running tests (this will take ~80 seconds)..."
        docker exec api pytest /fastApiProject/app/tests/ -q --tb=line
        if [ $? -ne 0 ]; then
            echo ""
            echo -e "${RED}❌ Tests failed. Fix errors before merging${NC}"
            exit 1
        fi
    fi

    echo ""
    echo "⚠️  WARNING: This action will:"
    echo "   • Merge dev → prod"
    echo "   • Push to origin/prod"
    echo "   • Trigger CI/CD pipeline"
    echo "   • Deploy to your production server"
    echo "   • Be LIVE to all users"
    echo ""
    read -p "Do you want to proceed? Type 'yes' to confirm: " CONFIRM

    if [ "$CONFIRM" != "yes" ]; then
        echo ""
        echo -e "${YELLOW}Merge cancelled by user${NC}"
        exit 0
    fi
else
    echo ""
    echo -e "${RED}❌ Safety checks failed${NC}"
    echo "Fix issues above before merging"
    exit 1
fi

# 6. Perform merge
echo ""
echo "🚀 Proceeding with merge..."
echo ""

echo "1️⃣  Switching to prod branch..."
git checkout prod

echo "2️⃣  Pulling latest prod branch..."
git pull origin prod

echo "3️⃣  Merging dev into prod..."
git merge --no-ff dev -m "Merge dev to prod: Model config management + optimizations ($(date +%Y-%m-%d))"

echo "4️⃣  Pushing to origin/prod (THIS TRIGGERS CI/CD)..."
git push origin prod

echo ""
echo "✅ Merge completed successfully!"
echo ""
echo "📊 Deployment Status:"
echo "   • Code pushed to origin/prod"
echo "   • CI/CD pipeline triggered"
echo "   • Check GitHub Actions for deployment progress"
echo ""
echo "⏱️  Typical deployment time: 5-10 minutes"
echo "🔗 Monitor at: https://github.com/CortoGyt/managia-project"
echo ""

# 7. Switch back to dev
echo "5️⃣  Switching back to dev for continued development..."
git checkout dev

echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗"
echo "║         PRODUCTION MERGE COMPLETE & LIVE               ║"
echo "╚════════════════════════════════════════════════════════════╝${NC}"
