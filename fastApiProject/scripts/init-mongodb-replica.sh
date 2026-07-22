#!/bin/bash

set -e  # Exit immediately on any error

# Wait for MongoDB to be ready
echo "Waiting for MongoDB to be ready..."
sleep 5

# Initialize replica set
echo "Initializing MongoDB replica set..."

# Capture output to check for "already initialized" error
output=$(mongosh --eval "
  rs.initiate({
    _id: 'rs0',
    members: [
      { _id: 0, host: 'mongodb:27017' }
    ]
  })
" --authenticationDatabase admin -u "${MONGO_USERNAME}" -p "${MONGO_PASSWORD}" mongodb://mongodb:27017 2>&1) || {
    # mongosh failed; check if it's the "already initialized" case
    if echo "$output" | grep -q "already initialized"; then
        echo "Replica set already initialized (idempotent restart detected)"
        echo "Replica set initialized successfully"
        exit 0
    else
        echo "ERROR: Failed to initialize replica set"
        echo "mongosh output: $output"
        exit 1
    fi
}

# Success case (no error from mongosh)
echo "Replica set initialization output: $output"

# Wait for replica set to stabilize
sleep 2

echo "Replica set initialized successfully"
exit 0
