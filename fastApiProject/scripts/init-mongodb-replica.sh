#!/bin/bash

# Wait for MongoDB to be ready
echo "Waiting for MongoDB to be ready..."
sleep 5

# Initialize replica set
echo "Initializing MongoDB replica set..."
mongosh --eval "
  rs.initiate({
    _id: 'rs0',
    members: [
      { _id: 0, host: 'mongodb:27017' }
    ]
  })
" --authenticationDatabase admin -u "${MONGO_USERNAME}" -p "${MONGO_PASSWORD}" mongodb://mongodb:27017

# Wait for replica set to stabilize
sleep 2

echo "Replica set initialized successfully"
