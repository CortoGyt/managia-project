#!/usr/bin/env bash
# Reproduit la CI sur ton poste : MongoDB en replica set dans un conteneur jetable (port 27018),
# puis toute la suite de tests avec les mêmes variables que le workflow GitHub.
#
# Usage, depuis n'importe où :   bash fastApiProject/scripts/reproduire-ci.sh
#
# Ne touche ni à ton MongoDB habituel (port 27017) ni à ses données : le conteneur
# "mongo-ci-local" est supprimé à la fin, avec son volume.

set -u
RACINE="$(cd "$(dirname "$0")/../.." && pwd)"
NOM=mongo-ci-local
PORT=27018

nettoyer() { docker rm -f -v "$NOM" >/dev/null 2>&1; }
trap nettoyer EXIT
nettoyer

echo "1/4 Démarrage de MongoDB en replica set (port $PORT)..."
docker run -d --name "$NOM" -p "127.0.0.1:$PORT:27017" \
  -e MONGO_INITDB_ROOT_USERNAME=testuser \
  -e MONGO_INITDB_ROOT_PASSWORD=testpass \
  -e KEY="$(openssl rand -base64 756 | tr -d '\n')" \
  --entrypoint bash mongo:8.2 -c \
  'printf "%s" "$KEY" > /etc/mongo-keyfile && chown mongodb:mongodb /etc/mongo-keyfile && chmod 400 /etc/mongo-keyfile && exec docker-entrypoint.sh mongod --replSet rs0 --keyFile /etc/mongo-keyfile --bind_ip_all' >/dev/null \
  || { echo "ERREUR : le conteneur n'a pas démarré."; exit 1; }

mongosh_admin() {
  docker exec "$NOM" mongosh --quiet -u testuser -p testpass --authenticationDatabase admin --eval "$1" 2>/dev/null || true
}

echo "2/4 Attente de MongoDB, puis initialisation du replica set..."
pret=0
for i in $(seq 1 60); do
  if [ "$(mongosh_admin 'db.adminCommand({ping:1}).ok')" = "1" ]; then pret=1; break; fi
  sleep 2
done
[ "$pret" = "1" ] || { echo "ERREUR : MongoDB ne répond pas. Journal :"; docker logs "$NOM" 2>&1 | tail -20; exit 1; }

mongosh_admin 'rs.initiate({_id: "rs0", members: [{_id: 0, host: "localhost:27017"}]})' >/dev/null
primaire=0
for i in $(seq 1 30); do
  if [ "$(mongosh_admin 'db.hello().isWritablePrimary')" = "true" ]; then primaire=1; break; fi
  sleep 2
done
[ "$primaire" = "1" ] || { echo "ERREUR : le replica set n'est pas devenu primaire. Journal :"; docker logs "$NOM" 2>&1 | tail -20; exit 1; }
echo "    replica set prêt"

echo "3/4 Lancement de la suite de tests (environ 2 à 3 minutes)..."
cd "$RACINE/fastApiProject" || exit 1
PYTHONPATH=. \
MONGO_USERNAME=testuser MONGO_PASSWORD=testpass MONGO_DB=managia_test \
MONGO_HOST="localhost:$PORT" SECRET_KEY=ci-secret-key DISABLE_RATE_LIMIT=true \
REQUIRE_TRANSACTIONS=1 REDIS_HOST=localhost \
pytest app/tests -q
code=$?

echo "4/4 Vérification : les tests ont-ils bien utilisé CE MongoDB ?"
compteurs="$(mongosh_admin 'db.getSiblingDB("managia_test").counters_db.countDocuments()')"
if [ -n "$compteurs" ] && [ "$compteurs" != "0" ]; then
  echo "    oui : $compteurs compteur(s) de numérotation écrit(s) dans le conteneur"
else
  echo "    ATTENTION : aucune trace des tests dans le conteneur. Ils ont probablement utilisé un autre MongoDB."
  echo "    Vérifie que MONGO_HOST et MONGO_USERNAME de l'environnement sont bien pris en compte par l'application."
fi
exit "$code"
