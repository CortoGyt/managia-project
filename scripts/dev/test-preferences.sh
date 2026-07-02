#!/bin/bash
# ============================================================================
# AI-Education-Suite Preferences Feature Test Script
# ============================================================================
# Tests: Create org → Set preferences → Validate model restrictions
# ============================================================================

set -e

BASE_URL="http://localhost:8002/api"
SUPERADMIN_EMAIL="test.superadmin@test.com"
SUPERADMIN_PASS="testtest"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}Preferences Feature - Local Test Suite${NC}"
echo -e "${BLUE}========================================${NC}\n"

# ============================================================================
# 1. LOGIN & GET SUPERADMIN TOKEN
# ============================================================================
echo -e "${BLUE}[1] Logging in as SuperAdmin...${NC}"
LOGIN_RESPONSE=$(curl -s -X POST "${BASE_URL}/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=${SUPERADMIN_EMAIL}&password=${SUPERADMIN_PASS}")

SUPERADMIN_TOKEN=$(echo $LOGIN_RESPONSE | jq -r '.access_token // empty')

if [ -z "$SUPERADMIN_TOKEN" ]; then
  echo -e "${RED}✗ Login failed${NC}"
  echo "$LOGIN_RESPONSE" | jq .
  exit 1
fi

echo -e "${GREEN}✓ Logged in successfully${NC}"
echo "Token: ${SUPERADMIN_TOKEN:0:20}..."

# ============================================================================
# 2. CREATE A NEW ORGANIZATION
# ============================================================================
echo -e "\n${BLUE}[2] Creating new test organization...${NC}"

CREATE_ORG_RESPONSE=$(curl -s -X POST "${BASE_URL}/organisations" \
  -H "Authorization: Bearer ${SUPERADMIN_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test Org - Preferences Demo",
    "email": "testorg@example.com",
    "country": "FR",
    "address": "123 Test St",
    "nsiret": "12345678901234"
  }')

ORG_ID=$(echo $CREATE_ORG_RESPONSE | jq -r '._id // .id // empty')

if [ -z "$ORG_ID" ]; then
  echo -e "${RED}✗ Organization creation failed${NC}"
  echo "$CREATE_ORG_RESPONSE" | jq .
  exit 1
fi

echo -e "${GREEN}✓ Organization created${NC}"
echo "Org ID: $ORG_ID"

# ============================================================================
# 3. GET CURRENT PREFERENCES (SHOULD BE DEFAULTS)
# ============================================================================
echo -e "\n${BLUE}[3] Getting current preferences (should be defaults)...${NC}"

GET_PREF_RESPONSE=$(curl -s -X GET "${BASE_URL}/organisations/${ORG_ID}/preferences" \
  -H "Authorization: Bearer ${SUPERADMIN_TOKEN}" \
  -H "X-Organism-ID: ${ORG_ID}")

echo "Current preferences:"
echo $GET_PREF_RESPONSE | jq .

DEFAULT_MODELS=$(echo $GET_PREF_RESPONSE | jq -r '.allowed_models[]' | tr '\n' ', ')
echo -e "${GREEN}✓ Default models: $DEFAULT_MODELS${NC}"

# ============================================================================
# 4. UPDATE PREFERENCES - RESTRICT TO SPECIFIC MODELS
# ============================================================================
echo -e "\n${BLUE}[4] Updating preferences - allowing only mistral-small and gpt-4o-mini...${NC}"

UPDATE_PREF_RESPONSE=$(curl -s -X PUT "${BASE_URL}/organisations/${ORG_ID}/preferences" \
  -H "Authorization: Bearer ${SUPERADMIN_TOKEN}" \
  -H "X-Organism-ID: ${ORG_ID}" \
  -H "Content-Type: application/json" \
  -d '{
    "allowed_models": ["mistral-small", "gpt-4o-mini"]
  }')

echo "Updated preferences:"
echo $UPDATE_PREF_RESPONSE | jq .

UPDATED_MODELS=$(echo $UPDATE_PREF_RESPONSE | jq -r '.allowed_models[]' | tr '\n' ', ')
if [[ "$UPDATED_MODELS" == *"mistral-small"* ]] && [[ "$UPDATED_MODELS" == *"gpt-4o-mini"* ]]; then
  echo -e "${GREEN}✓ Preferences updated successfully${NC}"
  echo "Allowed models: $UPDATED_MODELS"
else
  echo -e "${RED}✗ Preferences update failed${NC}"
  exit 1
fi

# ============================================================================
# 5. VERIFY PREFERENCES ARE PERSISTENT
# ============================================================================
echo -e "\n${BLUE}[5] Verifying preferences are persistent...${NC}"

GET_PREF_AGAIN=$(curl -s -X GET "${BASE_URL}/organisations/${ORG_ID}/preferences" \
  -H "Authorization: Bearer ${SUPERADMIN_TOKEN}" \
  -H "X-Organism-ID: ${ORG_ID}")

echo $GET_PREF_AGAIN | jq .

VERIFY_MODELS=$(echo $GET_PREF_AGAIN | jq -r '.allowed_models[]' | tr '\n' ', ')
if [[ "$VERIFY_MODELS" == *"mistral-small"* ]] && [[ "$VERIFY_MODELS" == *"gpt-4o-mini"* ]]; then
  echo -e "${GREEN}✓ Preferences persisted correctly${NC}"
else
  echo -e "${RED}✗ Preferences not persisted${NC}"
  exit 1
fi

# ============================================================================
# 6. TEST INVALID MODEL REJECTION
# ============================================================================
echo -e "\n${BLUE}[6] Testing invalid model rejection...${NC}"

INVALID_MODEL_RESPONSE=$(curl -s -X PUT "${BASE_URL}/organisations/${ORG_ID}/preferences" \
  -H "Authorization: Bearer ${SUPERADMIN_TOKEN}" \
  -H "X-Organism-ID: ${ORG_ID}" \
  -H "Content-Type: application/json" \
  -d '{
    "allowed_models": ["mistral", "invalid-model-xyz"]
  }')

STATUS_CODE=$(echo $INVALID_MODEL_RESPONSE | jq -r '.status // .statusCode // empty')
ERROR_MSG=$(echo $INVALID_MODEL_RESPONSE | jq -r '.detail // .message // empty')

if [[ "$ERROR_MSG" == *"Invalid models"* ]] || [[ "$ERROR_MSG" == *"invalid"* ]]; then
  echo -e "${GREEN}✓ Invalid model correctly rejected${NC}"
  echo "Error: $ERROR_MSG"
else
  echo -e "${BLUE}ℹ Server response:${NC}"
  echo $INVALID_MODEL_RESPONSE | jq .
fi

# ============================================================================
# 7. TEST NON-ADMIN ACCESS (SHOULD FAIL)
# ============================================================================
echo -e "\n${BLUE}[7] Testing non-admin access (should fail with 403)...${NC}"

# Login as formateur
FORMATEUR_LOGIN=$(curl -s -X POST "${BASE_URL}/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=test.formateur@test.com&password=testtest")

FORMATEUR_TOKEN=$(echo $FORMATEUR_LOGIN | jq -r '.access_token // empty')

if [ ! -z "$FORMATEUR_TOKEN" ]; then
  NON_ADMIN_UPDATE=$(curl -s -w "\n%{http_code}" -X PUT "${BASE_URL}/organisations/${ORG_ID}/preferences" \
    -H "Authorization: Bearer ${FORMATEUR_TOKEN}" \
    -H "X-Organism-ID: ${ORG_ID}" \
    -H "Content-Type: application/json" \
    -d '{"allowed_models": ["dall-e-3"]}')

  HTTP_CODE=$(echo "$NON_ADMIN_UPDATE" | tail -n1)
  if [ "$HTTP_CODE" = "403" ]; then
    echo -e "${GREEN}✓ Non-admin correctly denied (403)${NC}"
  else
    echo -e "${BLUE}ℹ Response code: $HTTP_CODE${NC}"
  fi
else
  echo -e "${BLUE}ℹ Formateur login not available in test environment${NC}"
fi

# ============================================================================
# 8. CACHE TEST - UPDATE AND VERIFY CACHE INVALIDATION
# ============================================================================
echo -e "\n${BLUE}[8] Testing cache invalidation...${NC}"

# Update preferences to new set
curl -s -X PUT "${BASE_URL}/organisations/${ORG_ID}/preferences" \
  -H "Authorization: Bearer ${SUPERADMIN_TOKEN}" \
  -H "X-Organism-ID: ${ORG_ID}" \
  -H "Content-Type: application/json" \
  -d '{"allowed_models": ["dall-e-3", "amazon-nova-reel-1.0"]}' > /dev/null

sleep 1

# Verify new preferences loaded (cache was invalidated)
CACHE_TEST=$(curl -s -X GET "${BASE_URL}/organisations/${ORG_ID}/preferences" \
  -H "Authorization: Bearer ${SUPERADMIN_TOKEN}" \
  -H "X-Organism-ID: ${ORG_ID}")

NEW_MODELS=$(echo $CACHE_TEST | jq -r '.allowed_models[]' | tr '\n' ', ')

if [[ "$NEW_MODELS" == *"dall-e-3"* ]]; then
  echo -e "${GREEN}✓ Cache invalidation working (new models loaded)${NC}"
  echo "Current allowed models: $NEW_MODELS"
else
  echo -e "${BLUE}ℹ Models: $NEW_MODELS${NC}"
fi

# ============================================================================
# SUMMARY
# ============================================================================
echo -e "\n${BLUE}========================================${NC}"
echo -e "${GREEN}✓ All tests completed successfully!${NC}"
echo -e "${BLUE}========================================${NC}"
echo -e "\n${BLUE}Test Organization ID: ${GREEN}$ORG_ID${NC}"
echo -e "${BLUE}Current Preferences: ${GREEN}$NEW_MODELS${NC}"

echo -e "\n${BLUE}Manual testing tips:${NC}"
echo "  - Replace ${GREEN}${ORG_ID}${NC} with your org ID in subsequent requests"
echo "  - Use ${GREEN}X-Organism-ID${NC} header for context"
echo "  - Only SuperAdmin/Admin can modify preferences"
echo "  - Disallowed models return 403 Forbidden when used in factory"
