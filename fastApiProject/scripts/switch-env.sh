
#!/bin/bash

# Changeur d'environnement: Contrôle centralisé
# Utilisation: ./switch-env.sh [dev|prod]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Aller à la racine du projet (deux niveaux au-dessus de scripts/)
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$PROJECT_ROOT"

APP_ENV="${1:-}"

# Valider l'entrée
if [[ -z "$APP_ENV" ]]; then
    echo "Utilisation: switch-env.sh [dev|prod]"
    echo ""
    echo "Configuration de l'environnement actuel:"
    if [[ -f "fastApiProject/.env" ]]; then
        grep "^APP_ENV=" fastApiProject/.env || echo "APP_ENV non défini dans .env"
    else
        echo "Aucun fichier .env trouvé"
    fi
    exit 1
fi

if [[ "$APP_ENV" != "dev" && "$APP_ENV" != "prod" ]]; then
    echo "Environnement invalide: $APP_ENV"
    echo "   Doit être soit « dev » soit « prod »"
    exit 1
fi

# Vérifier que le modèle existe
TEMPLATE_FILE="fastApiProject/.env.${APP_ENV}"
if [[ ! -f "$TEMPLATE_FILE" ]]; then
    echo "Modèle introuvable: $TEMPLATE_FILE"
    echo "   Répertoire de travail: $(pwd)"
    exit 1
fi

# Copier le modèle vers .env
cp "$TEMPLATE_FILE" "fastApiProject/.env"
echo "Basculé vers APP_ENV=$APP_ENV"

# Pour dev: Corriger MONGO_HOST pour utiliser « mongodb » (nom du service Docker) au lieu de localhost
if [[ "$APP_ENV" == "dev" ]]; then
    sed -i 's/^MONGO_HOST=localhost/MONGO_HOST=mongodb/' "fastApiProject/.env"
    echo "MONGO_HOST corrigé pour Docker: localhost → mongodb"
fi

# Afficher les paramètres clés
echo ""
echo "Paramètres clés pour l'environnement $APP_ENV:"
grep -E "^(APP_ENV|FRONTEND_BASE_URL|ALLOWED_ORIGINS|MONGO_HOST|HTTPS_ENABLED|NODE_ENV)" "fastApiProject/.env" | sed 's/^/   /'

echo ""
if [[ "$APP_ENV" == "prod" ]]; then
    echo "  MODE PRODUCTION ACTIVÉ"
    echo "   Avant d'exécuter: Examinez et mettez à jour ceux-ci dans fastApiProject/.env:"
    echo "   - SECRET_KEY (générer une nouvelle: openssl rand -hex 32)"
    echo "   - MONGO_USERNAME, MONGO_PASSWORD, MONGO_HOST"
    echo "   - Toutes les clés API et identifiants"
    echo "   - FRONTEND_BASE_URL et ALLOWED_ORIGINS"
    echo "   - SUPERADMIN_EMAIL et SUPERADMIN_PASSWORD"
    echo ""
    echo "   Ensuite exécutez: docker-compose -f docker-compose.yml up"
else
    echo "Mode développement prêt"
    echo "  Exécutez: docker-compose -f docker-compose.local.yml up"
fi

echo ""
echo "Modifications appliquées. Prochaines étapes:"
if [[ "$APP_ENV" == "prod" ]]; then
    echo "1. nano fastApiProject/.env  (modifier toutes les valeurs REPLACE-)"
    echo "2. docker-compose -f docker-compose.yml up -d"
else
    echo "1. docker-compose -f docker-compose.local.yml up -d"
fi
