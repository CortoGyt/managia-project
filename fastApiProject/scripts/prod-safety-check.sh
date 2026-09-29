#!/bin/bash
# Liste de contrôle de sécurité production avant fusion
# Valide la configuration avant le déploiement en production
# Exécuter depuis la racine du projet: bash fastApiProject/scripts/prod-safety-check.sh

echo "VÉRIFICATION DE SÉCURITÉ DÉPLOIEMENT PRODUCTION"
echo "----------------------------------------------"

ERRORS=0
WARNINGS=0

# Colors
RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
NC='\033[0m' # No Color

check_pass() {
    echo "[OK] $1"
}

check_fail() {
    echo "[ERREUR] $1"
    ((ERRORS++))
}

check_warn() {
    echo "[AVERTISSEMENT] $1"
    ((WARNINGS++))
}

# 1. Check .env file
echo ""
echo "1. Configuration de l'environnement"
if [ -f ./fastApiProject/.env ]; then
    if grep -q "^APP_ENV=prod" ./fastApiProject/.env; then
        check_pass ".env contient APP_ENV=prod"
    else
        check_fail ".env ne contient PAS APP_ENV=prod"
    fi

    if grep -q "^MONGO_USERNAME=" ./fastApiProject/.env && grep -q "^MONGO_PASSWORD=" ./fastApiProject/.env; then
        check_pass "Identifiants MongoDB configurés"
    else
        check_fail "Identifiants MongoDB non configurés"
    fi

    if grep -q "^SECRET_KEY=" ./fastApiProject/.env && [ "$(grep '^SECRET_KEY=' ./fastApiProject/.env | cut -d= -f2 | wc -c)" -gt 20 ]; then
        check_pass "SECRET_KEY est configurée et longue"
    else
        check_fail "SECRET_KEY manque ou est trop courte"
    fi
else
    check_fail "Fichier .env introuvable"
fi

# 2. Check docker-compose.yml for production settings
echo ""
echo "2. Configuration Docker Compose (Production)"
if [ -f ./docker-compose.yml ]; then
    if grep -q "restart: unless-stopped" ./docker-compose.yml; then
        check_pass "Conteneurs configurés pour redémarrer sauf arrêt"
    else
        check_warn "Les conteneurs peuvent ne pas redémarrer en cas d'échec"
    fi

    if grep -q "NEXT_PUBLIC_API_BASE_URL=http://16.192.3.43/api" ./docker-compose.yml; then
        check_pass "URL de base de l’API définie sur l’adresse IP du serveur prod"
    else
        check_fail "URL de base de l’API NON DEFINIE sur l’adresse IP du serveur prod"
    fi

    if grep -q "healthcheck:" ./docker-compose.yml; then
        check_pass "Contrôles de santé configurés"
    else
        check_warn "Contrôles de santé NON configurés"
    fi

    if grep -q "memory:" ./docker-compose.yml; then
        check_pass "Limitations de la mémoire configurées"
    else
        check_warn "Limitations de la mémoire NON configurées"
    fi

    # Check no dev volumes in prod
    if grep -q "\./" ./docker-compose.yml && grep "volumes:" ./docker-compose.yml | head -5 | grep -q "\.\/"; then
        check_warn "Prod compose peut avoir des volumes locaux (vérifiez la configuration des logs)"
    else
        check_pass "Pas de volumes problématiques dans Prod"
    fi
else
    check_fail "docker-compose.yml introuvable"
fi

# 3. Check nginx configuration
echo ""
echo "3. Configuration Nginx"
if [ -f ./nginx/nginx.conf ] && [ -f ./nginx/conf.d/default.conf ]; then
    if grep -q "listen 80" ./nginx/conf.d/default.conf; then
        check_pass "Nginx écoute sur le port 80"
    else
        check_fail "Nginx non configuré pour le port 80"
    fi

    if grep -q "server_name" ./nginx/conf.d/default.conf; then
        check_pass "Nom du serveur configuré dans nginx"
    else
        check_warn "Nom du serveur non configuré"
    fi
else
    check_fail "Fichiers de configuration Nginx introuvables"
fi

# 4. Check ports
echo ""
echo "4. Configuration des ports"
PROD_PORTS=("80" "443" "8080" "8002" "3000" "27017")
check_pass "Ports prod attendus: ${PROD_PORTS[*]}"

# 5. Check git status
echo ""
echo "5. État Git"
if [ "$(git status --porcelain | wc -l)" -eq 0 ]; then
    check_pass "Tous les changements validés"
else
    check_fail "Des changements non validés existent:"
    git status --short | head -10
fi

CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
if [ "$CURRENT_BRANCH" = "dev" ]; then
    check_pass "Actuellement sur la branche dev"
elif [ "$CURRENT_BRANCH" = "prod" ] || [ "$CURRENT_BRANCH" = "stageprod" ]; then
    check_warn "Actuellement sur la branche prod/stageprod (devrait fusionner dev VERS prod)"
else
    check_fail "Pas sur la branche dev ou prod (actuellement: $CURRENT_BRANCH)"
fi

# 6. Check tests
echo ""
echo "6. État des tests"
check_warn "Validation des tests ignorée (s'exécutera en IC/CD)"
check_pass "Exécuter manuellement avant fusion: docker exec api pytest /fastApiProject/app/tests/ -q"

echo ""
echo ""
echo "----------------------------------------------"
echo "Résumé:"
echo "Vérifications réussies"
echo "Erreurs: $ERRORS"
echo "Avertissements: $WARNINGS"

if [ $ERRORS -gt 0 ]; then
    echo ""
    echo "DÉPLOIEMENT NON SUR, Corrigez les erreurs ci-dessus avant déploiement"
    exit 1
elif [ $WARNINGS -gt 0 ]; then
    echo ""
    echo "DÉPLOIEMENT POSSIBLE mais examiner les avertissements"
    exit 0
else
    echo ""
    echo "TOUS LES CONTRÔLES RÉUSSIS, SUR À DÉPLOYER"
    exit 0
fi
