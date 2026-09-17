#!/bin/bash
# ============================================================================
# Preferences Feature - Manual Test Commands
# ============================================================================
# Run these commands one by one in your terminal
# ============================================================================

BASE_URL="http://localhost:8002/api"
SUPERADMIN_EMAIL="test.superadmin@test.com"
SUPERADMIN_PASS="testtest"

# Known test org ID (from test fixtures)
TEST_ORG_ID="69c2ab6efc63cb82d941e919"

echo "===================================="
echo "Preferences Testing - Manual Commands"
echo "===================================="
echo ""
echo "Using test org: $TEST_ORG_ID"
echo ""

# ============================================================================
# STEP 1: Login and get token
# ============================================================================
echo "[STEP 1] Login as SuperAdmin and get token"
echo "---"
echo "Command:"
cat << 'EOF'
curl -X POST "http://localhost:8002/api/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=test.superadmin@test.com&password=testtest" | jq .

# Save the access_token from response as: SUPERADMIN_TOKEN
# Example:
# export SUPERADMIN_TOKEN="eyJhbGciOiJIUzI1NiIs..."
EOF
echo ""

# ============================================================================
# STEP 2: Get current preferences (should be defaults)
# ============================================================================
echo ""
echo "[STEP 2] Get current preferences (will return defaults if not set)"
echo "---"
echo "Command:"
echo "curl -X GET \"http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences\" \\"
echo "  -H \"Authorization: Bearer \$SUPERADMIN_TOKEN\" \\"
echo "  -H \"X-Organism-ID: 69c2ab6efc63cb82d941e919\" | jq ."
echo ""

# ============================================================================
# STEP 3: Set preferences (restrict to specific models)
# ============================================================================
echo ""
echo "[STEP 3] Set preferences - allow only mistral-small and gpt-4o-mini"
echo "---"
echo "Command:"
cat << 'EOF'
curl -X PUT "http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences" \
  -H "Authorization: Bearer $SUPERADMIN_TOKEN" \
  -H "X-Organism-ID: 69c2ab6efc63cb82d941e919" \
  -H "Content-Type: application/json" \
  -d '{
    "allowed_models": ["mistral-small", "gpt-4o-mini"]
  }' | jq .
EOF
echo ""

# ============================================================================
# STEP 4: Verify preferences were updated
# ============================================================================
echo ""
echo "[STEP 4] Verify preferences were saved"
echo "---"
echo "Command:"
echo "curl -X GET \"http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences\" \\"
echo "  -H \"Authorization: Bearer \$SUPERADMIN_TOKEN\" \\"
echo "  -H \"X-Organism-ID: 69c2ab6efc63cb82d941e919\" | jq ."
echo ""

# ============================================================================
# STEP 5: Test invalid model rejection
# ============================================================================
echo ""
echo "[STEP 5] Try to set invalid model (should fail)"
echo "---"
echo "Command:"
cat << 'EOF'
curl -X PUT "http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences" \
  -H "Authorization: Bearer $SUPERADMIN_TOKEN" \
  -H "X-Organism-ID: 69c2ab6efc63cb82d941e919" \
  -H "Content-Type: application/json" \
  -d '{
    "allowed_models": ["mistral-small", "invalid-model-xyz"]
  }' | jq .
EOF
echo ""

# ============================================================================
# STEP 6: Test access control (non-admin should fail)
# ============================================================================
echo ""
echo "[STEP 6] Try to modify preferences as non-admin (should get 403)"
echo "---"
echo "First, login as Formateur:"
echo "FORMATEUR_TOKEN=\$(curl -s -X POST \"http://localhost:8002/api/auth/token\" \\"
echo "  -H \"Content-Type: application/x-www-form-urlencoded\" \\"
echo "  -d \"username=test.formateur@test.com&password=testtest\" | jq -r '.access_token')"
echo ""
echo "Then try to update:"
cat << 'EOF'
curl -X PUT "http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences" \
  -H "Authorization: Bearer $FORMATEUR_TOKEN" \
  -H "X-Organism-ID: 69c2ab6efc63cb82d941e919" \
  -H "Content-Type: application/json" \
  -d '{"allowed_models": ["dall-e-3"]}' | jq .
# Should return 403 Forbidden
EOF
echo ""

# ============================================================================
# STEP 7: Check all available models
# ============================================================================
echo ""
echo "[STEP 7] View model_config.json to see all available models"
echo "---"
echo "Command:"
echo "cat fastApiProject/app/connector/model_config.json | jq ."
echo ""

# ============================================================================
# STEP 8: Change preferences to different models
# ============================================================================
echo ""
echo "[STEP 8] Change preferences to different models"
echo "---"
echo "Command:"
cat << 'EOF'
curl -X PUT "http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences" \
  -H "Authorization: Bearer $SUPERADMIN_TOKEN" \
  -H "X-Organism-ID: 69c2ab6efc63cb82d941e919" \
  -H "Content-Type: application/json" \
  -d '{
    "allowed_models": ["dall-e-3", "amazon-nova-reel-1.0"]
  }' | jq .
EOF
echo ""

echo ""
echo "===================================="
echo "Copy-paste friendly combined workflow:"
echo "===================================="
cat << 'EOF'

# 1. Get token
export SUPERADMIN_TOKEN=$(curl -s -X POST "http://localhost:8002/api/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=test.superadmin@test.com&password=testtest" | jq -r '.access_token')

# 2. Check current (defaults)
curl -s -X GET "http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences" \
  -H "Authorization: Bearer $SUPERADMIN_TOKEN" \
  -H "X-Organism-ID: 69c2ab6efc63cb82d941e919" | jq '.allowed_models'

# 3. Set to mistral-small + gpt-4o-mini
curl -s -X PUT "http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences" \
  -H "Authorization: Bearer $SUPERADMIN_TOKEN" \
  -H "X-Organism-ID: 69c2ab6efc63cb82d941e919" \
  -H "Content-Type: application/json" \
  -d '{"allowed_models": ["mistral-small", "gpt-4o-mini"]}' | jq '.allowed_models'

# 4. Verify
curl -s -X GET "http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences" \
  -H "Authorization: Bearer $SUPERADMIN_TOKEN" \
  -H "X-Organism-ID: 69c2ab6efc63cb82d941e919" | jq '.allowed_models'

EOF
