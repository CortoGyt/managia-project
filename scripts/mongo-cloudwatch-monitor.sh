#!/bin/bash

# CloudWatch MongoDB Health Monitor
# Sends metrics to CloudWatch when MongoDB status changes

MONGO_CONTAINER="mongodb"
# Try to get instance ID from metadata service, fall back to the hardcoded value
DEFAULT_INSTANCE_ID="i-01344265fb053e572"
INSTANCE_ID=$(curl -s --connect-timeout 2 http://169.254.169.254/latest/meta-data/instance-id || echo "$DEFAULT_INSTANCE_ID")
# Region can be overridden by env; default to eu-north-1
REGION="${REGION:-eu-north-1}"
NAMESPACE="ManagiaMongoDB"
LOG_FILE="/home/ubuntu/managia-project/logs/mongodb-monitor.log"

# Create log directory if it doesn't exist
mkdir -p "$(dirname "$LOG_FILE")"

# Check if MongoDB container is running
if docker ps | grep -q "$MONGO_CONTAINER"; then
    CONTAINER_STATUS="running"
    # Check if healthy (via healthcheck)
    HEALTH=$(docker inspect "$MONGO_CONTAINER" --format='{{.State.Health.Status}}' 2>/dev/null)
    if [ "$HEALTH" = "healthy" ]; then
        METRIC_VALUE=1
        STATUS="Healthy"
    else
        METRIC_VALUE=0
        STATUS="Unhealthy ($HEALTH)"
    fi
else
    METRIC_VALUE=0
    STATUS="Not Running"
fi

# Send to CloudWatch (only if INSTANCE_ID is valid)
if [ -n "$INSTANCE_ID" ] && [ "$INSTANCE_ID" != "unknown" ]; then
    # Use proper dimensions syntax: Name=...,Value=...
    aws cloudwatch put-metric-data \
      --namespace "$NAMESPACE" \
      --metric-name MongoDBHealth \
      --value "$METRIC_VALUE" \
      --dimensions Name=Instance,Value="$INSTANCE_ID" \
      --region "$REGION" >> "$LOG_FILE" 2>&1

    AWS_EXIT=$?
    if [ $AWS_EXIT -eq 0 ]; then
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] CloudWatch metric sent: $STATUS (Instance=$INSTANCE_ID, Region=$REGION)" >> "$LOG_FILE"
    else
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] CloudWatch failed: $AWS_EXIT" >> "$LOG_FILE"
    fi
else
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] ERROR: Could not get INSTANCE_ID from metadata service" >> "$LOG_FILE"
fi

# Log status change if unhealthy
if [ "$METRIC_VALUE" -eq 0 ]; then
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] MongoDB Alert: $STATUS" >> "$LOG_FILE"
    
    # Optional: Send SNS notification (requires SNS topic setup)
    # aws sns publish --topic-arn "arn:aws:sns:eu-west-1:ACCOUNT_ID:MongoDBAlerts" \
    #   --message "MongoDB is $STATUS on $(hostname)" \
    #   --region "$REGION"
fi

exit 0
