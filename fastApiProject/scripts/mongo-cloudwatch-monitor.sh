#!/bin/bash

# Moniteur de santé MongoDB CloudWatch
# Envoie les métriques à CloudWatch quand l'état de MongoDB change

MONGO_CONTAINER="mongodb"
# Essayer d'obtenir l'ID instance du service de métadonnées, revenir à la valeur codée en dur
DEFAULT_INSTANCE_ID="i-01344265fb053e572"
INSTANCE_ID=$(curl -s --connect-timeout 2 http://169.254.169.254/latest/meta-data/instance-id || echo "$DEFAULT_INSTANCE_ID")
# La région peut être remplacée par une variable d'env; par défaut eu-north-1
REGION="${REGION:-eu-north-1}"
NAMESPACE="ManagiaMongoDB"
LOG_FILE="/home/ubuntu/managia-project/logs/mongodb-monitor.log"

# Créer le répertoire de journal s'il n'existe pas
mkdir -p "$(dirname "$LOG_FILE")"

# Vérifier si le conteneur MongoDB est en cours d'exécution
if docker ps | grep -q "$MONGO_CONTAINER"; then
    CONTAINER_STATUS="running"
    # Vérifier s'il est sain (via le contrôle de santé)
    HEALTH=$(docker inspect "$MONGO_CONTAINER" --format='{{.State.Health.Status}}' 2>/dev/null)
    if [ "$HEALTH" = "healthy" ]; then
        METRIC_VALUE=1
        STATUS="Sain"
    else
        METRIC_VALUE=0
        STATUS="Non sain ($HEALTH)"
    fi
else
    METRIC_VALUE=0
    STATUS="Non en cours d'exécution"
fi

# Envoyer à CloudWatch (seulement si INSTANCE_ID est valide)
if [ -n "$INSTANCE_ID" ] && [ "$INSTANCE_ID" != "unknown" ]; then
    # Utiliser la syntaxe appropriée des dimensions: Name=...,Value=...
    aws cloudwatch put-metric-data \
      --namespace "$NAMESPACE" \
      --metric-name MongoDBHealth \
      --value "$METRIC_VALUE" \
      --dimensions Name=Instance,Value="$INSTANCE_ID" \
      --region "$REGION" >> "$LOG_FILE" 2>&1

    AWS_EXIT=$?
    if [ $AWS_EXIT -eq 0 ]; then
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] Métrique CloudWatch envoyée: $STATUS (Instance=$INSTANCE_ID, Region=$REGION)" >> "$LOG_FILE"
    else
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] Échec de CloudWatch: $AWS_EXIT" >> "$LOG_FILE"
    fi
else
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] ERREUR: Impossible d'obtenir INSTANCE_ID du service de métadonnées" >> "$LOG_FILE"
fi

# Consigner le changement d'état s'il n'est pas sain
if [ "$METRIC_VALUE" -eq 0 ]; then
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] Alerte MongoDB: $STATUS" >> "$LOG_FILE"

    # Facultatif: Envoyer une notification SNS (nécessite la configuration du sujet SNS)
    # aws sns publish --topic-arn "arn:aws:sns:eu-west-1:ACCOUNT_ID:MongoDBAlerts" \
    #   --message "MongoDB est $STATUS sur $(hostname)" \
    #   --region "$REGION"
fi

exit 0
