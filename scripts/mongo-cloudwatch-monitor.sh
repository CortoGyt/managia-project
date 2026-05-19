#!/bin/bash

# CloudWatch MongoDB Health Monitor
# Sends metrics to CloudWatch when MongoDB status changes

MONGO_CONTAINER="mongodb"
INSTANCE_ID=$(curl -s http://169.254.169.254/latest/meta-data/instance-id 2>/dev/null || echo "unknown")
REGION="eu-west-1"
NAMESPACE="ManagiaMongoDB"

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

# Send to CloudWatch
aws cloudwatch put-metric-data \
  --namespace "$NAMESPACE" \
  --metric-name MongoDBHealth \
  --value "$METRIC_VALUE" \
  --dimensions Instance=$INSTANCE_ID \
  --region "$REGION"

if [ $? -eq 0 ]; then
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] CloudWatch metric sent: $STATUS" >> /var/log/mongodb-monitor.log
else
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] CloudWatch failed: $?" >> /var/log/mongodb-monitor.log
fi

# Log status change if unhealthy
if [ "$METRIC_VALUE" -eq 0 ]; then
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] MongoDB Alert: $STATUS" >> /var/log/mongodb-monitor.log
    
    # Optional: Send SNS notification (requires SNS topic setup)
    # aws sns publish --topic-arn "arn:aws:sns:eu-west-1:ACCOUNT_ID:MongoDBAlerts" \
    #   --message "MongoDB is $STATUS on $(hostname)" \
    #   --region "$REGION"
fi

exit 0
