#!/bin/bash
# ============================================================================
# Fonctionnalité Préférences - Commandes de test manuel
# ============================================================================
# Exécutez ces commandes une par une dans votre terminal
# ============================================================================

BASE_URL="http://localhost:8002/api"
SUPERADMIN_EMAIL="test.superadmin@test.com"
SUPERADMIN_PASS="testtest"

# Known test org ID (from test fixtures)
TEST_ORG_ID="69c2ab6efc63cb82d941e919"

echo "===================================="
echo "Test des préférences - Commandes manuelles"
echo "===================================="
echo ""
echo "Utilisation de l'org de test: $TEST_ORG_ID"
echo ""

# ============================================================================
# ÉTAPE 1: Connexion et obtention du jeton
# ============================================================================
echo "[ÉTAPE 1] Connexion en tant que SuperAdmin et obtention du jeton"
echo "---"
echo "Commande:"
cat << 'EOF'
curl -X POST "http://localhost:8002/api/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=test.superadmin@test.com&password=testtest" | jq .

# Enregistrez le access_token de la réponse comme: SUPERADMIN_TOKEN
# Exemple:
# export SUPERADMIN_TOKEN="eyJhbGciOiJIUzI1NiIs..."
EOF
echo ""

# ============================================================================
# ÉTAPE 2: Récupérer les préférences actuelles (devrait être les valeurs par défaut)
# ============================================================================
echo ""
echo "[ÉTAPE 2] Récupérer les préférences actuelles (retournera les valeurs par défaut si non défini)"
echo "---"
echo "Commande:"
echo "curl -X GET \"http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences\" \\"
echo "  -H \"Authorization: Bearer \$SUPERADMIN_TOKEN\" \\"
echo "  -H \"X-Organism-ID: 69c2ab6efc63cb82d941e919\" | jq ."
echo ""

# ============================================================================
# ÉTAPE 3: Définir les préférences (restreindre aux modèles spécifiques)
# ============================================================================
echo ""
echo "[ÉTAPE 3] Définir les préférences - autoriser uniquement mistral-small et gpt-4o-mini"
echo "---"
echo "Commande:"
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
# ÉTAPE 4: Vérifier que les préférences ont été mises à jour
# ============================================================================
echo ""
echo "[ÉTAPE 4] Vérifier que les préférences ont été enregistrées"
echo "---"
echo "Commande:"
echo "curl -X GET \"http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences\" \\"
echo "  -H \"Authorization: Bearer \$SUPERADMIN_TOKEN\" \\"
echo "  -H \"X-Organism-ID: 69c2ab6efc63cb82d941e919\" | jq ."
echo ""

# ============================================================================
# ÉTAPE 5: Test du rejet de modèle invalide
# ============================================================================
echo ""
echo "[ÉTAPE 5] Essayer de définir un modèle invalide (devrait échouer)"
echo "---"
echo "Commande:"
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
# ÉTAPE 6: Test du contrôle d'accès (non-administrateur devrait échouer)
# ============================================================================
echo ""
echo "[ÉTAPE 6] Essayer de modifier les préférences en tant que non-administrateur (devrait obtenir 403)"
echo "---"
echo "D'abord, connectez-vous en tant que Formateur:"
echo "FORMATEUR_TOKEN=\$(curl -s -X POST \"http://localhost:8002/api/auth/token\" \\"
echo "  -H \"Content-Type: application/x-www-form-urlencoded\" \\"
echo "  -d \"username=test.formateur@test.com&password=testtest\" | jq -r '.access_token')"
echo ""
echo "Ensuite, essayez de mettre à jour:"
cat << 'EOF'
curl -X PUT "http://localhost:8002/api/organisations/69c2ab6efc63cb82d941e919/preferences" \
  -H "Authorization: Bearer $FORMATEUR_TOKEN" \
  -H "X-Organism-ID: 69c2ab6efc63cb82d941e919" \
  -H "Content-Type: application/json" \
  -d '{"allowed_models": ["dall-e-3"]}' | jq .
# Devrait retourner 403 Forbidden
EOF
echo ""

# ============================================================================
# ÉTAPE 7: Vérifier tous les modèles disponibles
# ============================================================================
echo ""
echo "[ÉTAPE 7] Afficher model_config.json pour voir tous les modèles disponibles"
echo "---"
echo "Commande:"
echo "cat fastApiProject/app/connector/model_config.json | jq ."
echo ""

# ============================================================================
# ÉTAPE 8: Changer les préférences en différents modèles
# ============================================================================
echo ""
echo "[ÉTAPE 8] Changer les préférences en différents modèles"
echo "---"
echo "Commande:"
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
echo "Flux de travail combiné facile à copier-coller:"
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
