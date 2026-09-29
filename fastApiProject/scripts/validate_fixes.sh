#!/bin/bash

# Script de validation pour vérifier les correctifs critiques
# Utilisation: bash scripts/validate_fixes.sh

set -e

echo "Vérification de l'implémentation des correctifs critiques..."
echo "================================================"

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

ERRORS=0

# Fonction pour vérifier l'existence d'un fichier
check_file() {
    local file=$1
    local description=$2

    if [ -f "$file" ]; then
        echo -e "${GREEN}✓${NC} $description existe"
    else
        echo -e "${RED}✗${NC} $description NON TROUVÉ: $file"
        ERRORS=$((ERRORS+1))
    fi
}

# Fonction pour vérifier l'existence du contenu dans le fichier
check_content() {
    local file=$1
    local content=$2
    local description=$3

    if grep -q "$content" "$file" 2>/dev/null; then
        echo -e "${GREEN}✓${NC} $description"
    else
        echo -e "${RED}✗${NC} $description NON TROUVÉ dans $file"
        ERRORS=$((ERRORS+1))
    fi
}

echo ""
echo "Vérification des nouveaux fichiers..."
echo "------------------------"

check_file "fastApiProject/app/core/constants.py" "Module de constantes"
check_file "fastApiProject/app/core/logger.py" "Module de logger"
check_file "fastApiProject/app/core/validators.py" "Module de validateurs"
check_file "reactapp/hooks/useAuthFetch.ts" "Crochet useAuthFetch"
check_file "CRITICAL_FIXES_IMPLEMENTED.md" "Documentation des correctifs"

echo ""
echo "Vérification des correctifs de sécurité..."
echo "-----------------------------"

# Check password hashing fix
check_content "fastApiProject/app/models/users_model.py" \
    "validate_password_field" \
    "Validateur de mot de passe corrigé (pas de hachage dans le validateur)"

check_content "fastApiProject/app/crud/users_crud.py" \
    "hash_password(plain_password)" \
    "Hachage du mot de passe dans la couche CRUD"

# Check error handling
check_content "fastApiProject/app/api/endpoints/csv_import.py" \
    "except pd.errors.ParserError" \
    "Gestion spécifique des erreurs d'analyseur CSV"

check_content "fastApiProject/app/api/endpoints/csv_import.py" \
    "except UnicodeDecodeError" \
    "Gestion spécifique des erreurs d'encodage"

# Check logging
check_content "fastApiProject/app/connector/connectorBDD.py" \
    "logger.info" \
    "Logger MongoDB implémenté"

check_content "fastApiProject/app/api/endpoints/csv_import.py" \
    "logger.info\|logger.error" \
    "Journalisation de l'import CSV"

# Check CORS
check_content "fastApiProject/main.py" \
    'allow_methods=\["GET"' \
    "Méthodes CORS restrictives"

check_content "fastApiProject/main.py" \
    'allow_headers=\["authorization"' \
    "En-têtes CORS restrictifs"

# Check input validation references
check_content "fastApiProject/app/api/endpoints/csv_import.py" \
    "MAX_FILE_SIZE_BYTES" \
    "Validation de la taille des fichiers avec les constantes"

check_content "fastApiProject/app/core/csv_import.py" \
    "validate_email" \
    "Fonction de validation de l'email"

echo ""
echo "Vérification de la configuration..."
echo "----------------------------"

check_content "fastApiProject/main.py" \
    "/health" \
    "Point de terminaison de contrôle de santé ajouté"

check_content "fastApiProject/app/core/constants.py" \
    "EMAIL_REGEX\|PASSWORD_MIN_LENGTH\|MAX_FILE_SIZE_BYTES" \
    "Constantes centralisées"

echo ""
echo "================================================"

if [ $ERRORS -eq 0 ]; then
    echo -e "${GREEN}✓ Tous les correctifs critiques ont été validés avec succès!${NC}"
    exit 0
else
    echo -e "${RED}✗ $ERRORS éléments manquants trouvés${NC}"
    echo -e "${YELLOW}Veuillez consulter le fichier CRITICAL_FIXES_IMPLEMENTED.md${NC}"
    exit 1
fi
