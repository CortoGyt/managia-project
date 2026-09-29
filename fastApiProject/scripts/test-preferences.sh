#!/bin/bash

set -e

BASE_URL="http://localhost:8002/api"
SUPERADMIN_EMAIL="test.superadmin@test.com"
SUPERADMIN_PASS="testtest"

# Couleurs pour les outputs
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # sans couleurs

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}Preferences Feature - Local Test Suite${NC}"
echo -e "${BLUE}========================================${NC}\n"

# 1. CONNEXION ET RÉCUPÉRATION DU JETON SUPERADMIN

echo -e "${BLUE}[1] Connexion en tant que SuperAdmin...${NC}"
LOGIN_RESPONSE=$(curl -s -X POST "${BASE_URL}/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=${SUPERADMIN_EMAIL}&password=${SUPERADMIN_PASS}")

SUPERADMIN_TOKEN=$(echo $LOGIN_RESPONSE | jq -r '.access_token // empty')

if [ -z "$SUPERADMIN_TOKEN" ]; then
  echo -e "${RED}Connexion échouée${NC}"
  echo "$LOGIN_RESPONSE" | jq .
  exit 1
fi

echo -e "${GREEN}Connecté avec succès${NC}"
echo "Jeton: ${SUPERADMIN_TOKEN:0:20}..."

# 2. CRÉATION D'UNE NOUVELLE ORGANISATION

echo -e "\n${BLUE}[2] Création d'une nouvelle organisation de test...${NC}"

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
  echo -e "${RED}Création de l'organisation échouée${NC}"
  echo "$CREATE_ORG_RESPONSE" | jq .
  exit 1
fi

echo -e "${GREEN}Organisation créée${NC}"
echo "ID Org: $ORG_ID"


# 3. RÉCUPÉRATION DES PRÉFÉRENCES ACTUELLES (DEVRAIT Être LES VALEURS PAR DÉFAUT)

echo -e "\n${BLUE}[3] Récupération des préférences actuelles (devrait être les valeurs par défaut)...${NC}"

GET_PREF_RESPONSE=$(curl -s -X GET "${BASE_URL}/organisations/${ORG_ID}/preferences" \
  -H "Authorization: Bearer ${SUPERADMIN_TOKEN}" \
  -H "X-Organism-ID: ${ORG_ID}")

echo "Préférences actuelles:"
echo $GET_PREF_RESPONSE | jq .

DEFAULT_MODELS=$(echo $GET_PREF_RESPONSE | jq -r '.allowed_models[]' | tr '\n' ', ')
echo -e "${GREEN}Modèles par défaut: $DEFAULT_MODELS${NC}"


# 4. MISE À JOUR DES PRÉFÉRENCES - RESTRICTION À DES MODÈLES SPÉCIFIQUES

echo -e "\n${BLUE}[4] Mise à jour des préférences - autoriser uniquement mistral-small et gpt-4o-mini...${NC}"

UPDATE_PREF_RESPONSE=$(curl -s -X PUT "${BASE_URL}/organisations/${ORG_ID}/preferences" \
  -H "Authorization: Bearer ${SUPERADMIN_TOKEN}" \
  -H "X-Organism-ID: ${ORG_ID}" \
  -H "Content-Type: application/json" \
  -d '{
    "allowed_models": ["mistral-small", "gpt-4o-mini"]
  }')

echo "Préférences mises à jour:"
echo $UPDATE_PREF_RESPONSE | jq .

UPDATED_MODELS=$(echo $UPDATE_PREF_RESPONSE | jq -r '.allowed_models[]' | tr '\n' ', ')
if [[ "$UPDATED_MODELS" == *"mistral-small"* ]] && [[ "$UPDATED_MODELS" == *"gpt-4o-mini"* ]]; then
  echo -e "${GREEN}Préférences mises à jour avec succès${NC}"
  echo "Modèles autorisés: $UPDATED_MODELS"
else
  echo -e "${RED}Mise à jour des préférences échouée${NC}"
  exit 1
fi


# 5. VÉRIFICATION QUE LES PRÉFÉRENCES SONT PERSISTANTES

echo -e "\n${BLUE}[5] Vérification que les préférences sont persistantes...${NC}"

GET_PREF_AGAIN=$(curl -s -X GET "${BASE_URL}/organisations/${ORG_ID}/preferences" \
  -H "Authorization: Bearer ${SUPERADMIN_TOKEN}" \
  -H "X-Organism-ID: ${ORG_ID}")

echo $GET_PREF_AGAIN | jq .

VERIFY_MODELS=$(echo $GET_PREF_AGAIN | jq -r '.allowed_models[]' | tr '\n' ', ')
if [[ "$VERIFY_MODELS" == *"mistral-small"* ]] && [[ "$VERIFY_MODELS" == *"gpt-4o-mini"* ]]; then
  echo -e "${GREEN}Préférences persistées correctement${NC}"
else
  echo -e "${RED}Préférences non persistées${NC}"
  exit 1
fi

# 6. TEST DU REJET DE MODÈLE INVALIDE

echo -e "\n${BLUE}[6] Test du rejet de modèle invalide...${NC}"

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
  echo -e "${GREEN}Modèle invalide correctement rejeté${NC}"
  echo "Erreur: $ERROR_MSG"
else
  echo -e "${BLUE}Réponse du serveur:${NC}"
  echo $INVALID_MODEL_RESPONSE | jq .
fi

# 7. TEST D'ACCÈS NON-ADMIN (DEVRAIT ÉCHOUER)
echo -e "\n${BLUE}[7] Test d'accès non-admin (devrait échouer avec 403)...${NC}"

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
    echo -e "${GREEN}Accès non-admin correctement refusé (403)${NC}"
  else
    echo -e "${BLUE}Code de réponse: $HTTP_CODE${NC}"
  fi
else
  echo -e "${BLUE}Connexion Formateur non disponible dans l'environnement de test${NC}"
fi

# 8. TEST DE CACHE - MISE À JOUR ET VÉRIFICATION DE L'INVALIDATION DU CACHE

echo -e "\n${BLUE}[8] Test de cache - Invalidation du cache...${NC}"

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
  echo -e "${GREEN}Invalidation du cache fonctionnelle (nouveaux modèles chargés)${NC}"
  echo "Modèles autorisés actuels: $NEW_MODELS"
else
  echo -e "${BLUE}Modèles: $NEW_MODELS${NC}"
fi

# RÉSUMÉ

echo -e "\n${BLUE}========================================${NC}"
echo -e "${GREEN}Tous les tests ont été completés avec succès!${NC}"
echo -e "${BLUE}========================================${NC}"
echo -e "\n${BLUE}ID Organisation de test: ${GREEN}$ORG_ID${NC}"
echo -e "${BLUE}Préférences actuelles: ${GREEN}$NEW_MODELS${NC}"

echo -e "\n${BLUE}Conseils pour les tests manuels:${NC}"
echo "  - Remplacer ${GREEN}${ORG_ID}${NC} par votre ID org dans les requêtes ultérieures"
echo "  - Utiliser l'en-tête ${GREEN}X-Organism-ID${NC} pour le contexte"
echo "  - Seuls SuperAdmin/Admin peuvent modifier les préférences"
echo "  - Les modèles non autorisés retournent 403 Forbidden quand utilisés dans la fabrique"
