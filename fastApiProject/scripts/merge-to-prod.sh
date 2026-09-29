#!/bin/bash
# Validation et confirmation avant fusion production
# Exécute les vérifications de sécurité et demande une confirmation avant la fusion
# Exécuter depuis la racine du projet: bash fastApiProject/scripts/merge-to-prod.sh

set -e

echo ""
echo "VÉRIFICATION ET CONFIRMATION DE FUSION PRODUCTION"
echo "Cela déclenchera l'IC/CD et déploiera sur votre serveur!"
echo ""

# Colors
RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

# 1. Check current branch
CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
echo "Branche actuelle: $CURRENT_BRANCH"

if [ "$CURRENT_BRANCH" != "dev" ]; then
    echo -e "${RED}ERREUR: Vous devez être sur la branche « dev » pour fusionner vers prod${NC}"
    exit 1
fi

echo -e "${GREEN}Sur la bonne branche (dev)${NC}"
echo ""

# 2. Run safety checks
echo "Exécution des vérifications de sécurité production..."
echo ""

if [ -f ./fastApiProject/scripts/prod-safety-check.sh ]; then
    bash ./fastApiProject/scripts/prod-safety-check.sh
    SAFETY_STATUS=$?
else
    echo -e "${YELLOW}Script de vérification de sécurité introuvable${NC}"
    SAFETY_STATUS=0
fi

echo ""

# 3. Show merge plan
echo "Plan de fusion:"
echo "   - Basculer vers la branche prod"
echo "   - Fusionner dev dans prod (drapeau --no-ff)"
echo "   - Pousser vers origin/prod (déclenche l'IC/CD)"
echo ""

# 4. Show recent commits
echo "Commits récents dans dev:"
git log --oneline -5 dev

echo ""

# 5. Get confirmation
if [ $SAFETY_STATUS -eq 0 ]; then
    echo ""
    echo -e "${BLUE}Prêt à fusionner vers la production.${NC}"
    echo ""
    echo "Exécuter les tests avant la fusion (facultatif)?"
    echo "   (Recommandé si vous avez modifié le code)"
    echo "   (L'IC/CD exécutera de toute façon les tests après la fusion)"
    read -p "Exécuter les tests? (o/n, par défaut n): " RUN_TESTS

    if [ "$RUN_TESTS" = "o" ] || [ "$RUN_TESTS" = "oui" ]; then
        echo ""
        echo "Exécution des tests (cela prendra environ 80 secondes)..."
        docker exec api pytest /fastApiProject/app/tests/ -q --tb=line
        if [ $? -ne 0 ]; then
            echo ""
            echo -e "${RED}Les tests ont échoué. Corrigez les erreurs avant de fusionner${NC}"
            exit 1
        fi
    fi

    echo ""
    echo "ATTENTION: Cette action va:"
    echo "   - Fusionner dev vers prod"
    echo "   - Pousser vers origin/prod"
    echo "   - Déclencher le pipeline CI/CD"
    echo "   - Déployer sur votre serveur production"
    echo "   - Être EN DIRECT pour tous les utilisateurs"
    echo ""
    read -p "Voulez-vous continuer? Tapez « oui » pour confirmer: " CONFIRM

    if [ "$CONFIRM" != "oui" ]; then
        echo ""
        echo -e "${YELLOW}Fusion annulée par l'utilisateur${NC}"
        exit 0
    fi
else
    echo ""
    echo -e "${RED}Les vérifications de sécurité ont échoué${NC}"
    echo "Corrigez les problèmes ci-dessus avant de fusionner"
    exit 1
fi

# 6. Perform merge
echo ""
echo "Progression de la fusion..."
echo ""

echo "1. Basculement vers la branche prod..."
git checkout prod

echo "2. Récupération de la dernière branche prod..."
git pull origin prod

echo "3. Fusion de dev dans prod..."
git merge --no-ff dev -m "Fusion dev vers prod: Gestion de la configuration des modèles + optimisations ($(date +%Y-%m-%d))"

echo "4. Poussée vers origin/prod (CECI DÉCLENCHE L'IC/CD)..."
git push origin prod

echo ""
echo "Fusion complétée avec succès!"
echo ""
echo "État du déploiement:"
echo "   - Code poussé vers origin/prod"
echo "   - Pipeline IC/CD déclenché"
echo "   - Vérifiez GitHub Actions pour la progression du déploiement"
echo ""
echo "Temps de déploiement typique: 5-10 minutes"
echo "Surveillance sur: https://github.com/CortoGyt/managia-project"
echo ""

# 7. Switch back to dev
echo "5. Retour à dev pour poursuivre le développement..."
git checkout dev

echo ""
echo -e "${GREEN}FUSION PRODUCTION COMPLÉTÉE ET EN DIRECT${NC}"
echo ""
