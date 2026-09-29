#!/bin/bash

set -e  # Quittez immédiatement en cas d'erreur

# Attendre que MongoDB soit prêt
echo "Attendre que MongoDB soit prêt..."
sleep 5

# Initialise le replica set
echo "Initialisation du replica set MongoDB..."

# Capturer la sortie pour vérifier l'erreur « déjà initialisé »
output=$(mongosh --eval "
  rs.initiate({
    _id: 'rs0',
    members: [
      { _id: 0, host: 'mongodb:27017' }
    ]
  })
" --authenticationDatabase admin -u "${MONGO_USERNAME}" -p "${MONGO_PASSWORD}" mongodb://mongodb:27017 2>&1) || {
    # mongosh a échoué, vérifier s'il s'agit du cas « déjà initialisé »
    if echo "$output" | grep -q "already initialized"; then
        echo "Replica set déjà initialisé (redémarrage idempotent détecté)"
        echo "Replica set initialisé avec succès"
        exit 0
    else
        echo "ERREUR: Impossible d'initialiser le replica set"
        echo "Sortie mongosh: $output"
        exit 1
    fi
}

# Cas de succès (pas d'erreur de mongosh)
echo "Sortie d'initialisation du replica set: $output"

# Attendre la stabilisation du replica set
sleep 2

echo "Replica set initialisé avec succès"
exit 0
