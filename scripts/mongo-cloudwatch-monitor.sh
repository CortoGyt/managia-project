#!/bin/bash

# CloudWatch MongoDB Health Monitor
# Sends metrics to CloudWatch when MongoDB status changes

MONGO_CONTAINER="mongodb"
# Try metadata service first, fall back to AWS CLI
INSTANCE_ID=$(curl -s --max-time 1 http://169.254.169.254/latest/meta-data/instance-id 2>/dev/null)
if [ -z "$INSTANCE_ID" ]; then
    INSTANCE_ID=$(aws ec2 describe-instances \
      --filters "Name=instance-state-name,Values=running" \
      --query 'Reservations[0].Instances[0].InstanceId' \
      --region eu-west-1 \
      --output text 2>/dev/null)
fi
REGION="eu-west-1"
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
    aws cloudwatch put-metric-data \
      --namespace "$NAMESPACE" \
      --metric-name MongoDBHealth \
      --value "$METRIC_VALUE" \
      --dimensions Instance=$INSTANCE_ID \
      --region "$REGION"

    if [ $? -eq 0 ]; then
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] CloudWatch metric sent: $STATUS" >> "$LOG_FILE"
    else
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] CloudWatch failed: $?" >> "$LOG_FILE"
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
