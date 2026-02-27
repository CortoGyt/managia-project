#!/bin/bash

# Validation script to verify critical fixes
# Usage: bash scripts/validate_fixes.sh

set -e

echo "🔍 Validating Critical Fixes Implementation..."
echo "================================================"

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

ERRORS=0

# Function to check if file exists
check_file() {
    local file=$1
    local description=$2
    
    if [ -f "$file" ]; then
        echo -e "${GREEN}✓${NC} $description exists"
    else
        echo -e "${RED}✗${NC} $description NOT FOUND: $file"
        ERRORS=$((ERRORS+1))
    fi
}

# Function to check if content exists in file
check_content() {
    local file=$1
    local content=$2
    local description=$3
    
    if grep -q "$content" "$file" 2>/dev/null; then
        echo -e "${GREEN}✓${NC} $description"
    else
        echo -e "${RED}✗${NC} $description NOT FOUND in $file"
        ERRORS=$((ERRORS+1))
    fi
}

echo ""
echo "📁 Checking new files..."
echo "------------------------"

check_file "fastApiProject/app/core/constants.py" "Constants module"
check_file "fastApiProject/app/core/logger.py" "Logger module"
check_file "fastApiProject/app/core/validators.py" "Validators module"
check_file "reactapp/hooks/useAuthFetch.ts" "useAuthFetch hook"
check_file "CRITICAL_FIXES_IMPLEMENTED.md" "Fixes documentation"

echo ""
echo "🔒 Checking security fixes..."
echo "-----------------------------"

# Check password hashing fix
check_content "fastApiProject/app/models/users_model.py" \
    "validate_password_field" \
    "Password validator fixed (no hashing in validator)"

check_content "fastApiProject/app/crud/users_crud.py" \
    "hash_password(plain_password)" \
    "Password hashing in CRUD layer"

# Check error handling
check_content "fastApiProject/app/api/endpoints/csv_import.py" \
    "except pd.errors.ParserError" \
    "Specific CSV parser error handling"

check_content "fastApiProject/app/api/endpoints/csv_import.py" \
    "except UnicodeDecodeError" \
    "Specific encoding error handling"

# Check logging
check_content "fastApiProject/app/connector/connectorBDD.py" \
    "logger.info" \
    "MongoDB logger implemented"

check_content "fastApiProject/app/api/endpoints/csv_import.py" \
    "logger.info\|logger.error" \
    "CSV import logging"

# Check CORS
check_content "fastApiProject/main.py" \
    'allow_methods=\["GET"' \
    "Restrictive CORS methods"

check_content "fastApiProject/main.py" \
    'allow_headers=\["authorization"' \
    "Restrictive CORS headers"

# Check input validation references
check_content "fastApiProject/app/api/endpoints/csv_import.py" \
    "MAX_FILE_SIZE_BYTES" \
    "File size validation using constants"

check_content "fastApiProject/app/core/csv_import.py" \
    "validate_email" \
    "Email validation function"

echo ""
echo "📝 Checking configuration..."
echo "----------------------------"

check_content "fastApiProject/main.py" \
    "/health" \
    "Health check endpoint added"

check_content "fastApiProject/app/core/constants.py" \
    "EMAIL_REGEX\|PASSWORD_MIN_LENGTH\|MAX_FILE_SIZE_BYTES" \
    "Constants centralized"

echo ""
echo "================================================"

if [ $ERRORS -eq 0 ]; then
    echo -e "${GREEN}✓ All critical fixes validated successfully!${NC}"
    exit 0
else
    echo -e "${RED}✗ Found $ERRORS missing items${NC}"
    echo -e "${YELLOW}Please review the CRITICAL_FIXES_IMPLEMENTED.md file${NC}"
    exit 1
fi
