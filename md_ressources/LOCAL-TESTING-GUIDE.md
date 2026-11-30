# Guide de développement et de test en local

## Présentation

Ce guide explique comment lancer et tester AI Education Suite en local.

---

## Démarrage rapide

### Option 1 : Stack complète avec Docker

```bash
cd ~/AI-Education-Suite

# Préparer l'environnement (une seule fois) : copier le modèle, puis remplir les valeurs
# (voir la section « Variables d'environnement » plus bas)
cp fastApiProject/.env.example fastApiProject/.env
cp fastApiProject/.env .env   # le compose local lit MONGO_* à la racine

# Démarrer tous les services
docker compose -f docker-compose.local.yml up -d

# Vérifier le statut
docker ps
```

Pour travailler avec le rechargement à chaud du front, ajouter le second fichier :

```bash
docker compose -f docker-compose.local.yml -f docker-compose.dev.yml up -d
```

### Services disponibles

| Service (compose) | Conteneur  | Port hôte | Port conteneur | Notes                                                                                                   |
|-------------------|------------|-----------|----------------|---------------------------------------------------------------------------------------------------------|
| `reactapp`        | `react`    | 3000      | 3000           | Front Next.js                                                                                           |
| `fastapi`         | `api`      | 8002      | 8000           | `root_path="/api"`                                                                                      |
| `mongodb`         | `mongodb`  | 27017     | 27017          | Replica set (transactions activées)                                                                     |
| `mongo-init`      | `mongo-init` | -       | -              | Initialise le replica set au démarrage via `fastApiProject/scripts/init-mongodb-replica.sh`, puis s'arrête |
| `redis`           | `redis`    | 6379      | 6379           | Cache et sessions                                                                                       |

Il n'y a pas de nginx en local : le front appelle l'API directement sur `http://localhost:8002/api` (variable `NEXT_PUBLIC_API_BASE_URL` de `docker-compose.local.yml`). En production, nginx ajoute le préfixe `/api` devant l'API.

### Health check

```bash
curl http://localhost:8002/api/health
# {"status":"healthy","services":{"mongodb":"connected"}}
```

`GET /health` interroge MongoDB et renvoie `"status": "healthy"` ; si MongoDB ne répond pas, il renvoie un code 503 avec `"status": "unhealthy"`. C'est cette route qu'utilisent les contrôles de déploiement.

Le `GET /` racine renvoie seulement un message d'accueil :

```bash
curl http://localhost:8002/api/
# {"message": "Bienvenue sur le service API Manag'IA", "status": "operational"}
```

---

## Routes principales (préfixes montés dans `main.py`)

| Préfixe             | Router(s)                          |
|---------------------|-------------------------------------|
| `/auth`             | login, finalize_auth               |
| `/users`            | users, users_management            |
| `/users/import`     | csv_import                         |
| `/sessions`         | sessions                           |
| `/session-templates`| session_templates                  |
| `/groups`           | groups                             |
| `/prompts`          | prompts                            |
| `/images`           | image                              |
| `/videos`           | video                              |
| `/factures`         | factures                           |
| `/organismes`       | organismes, preferences            |
| `/models`           | models                             |
| `/usage`            | usage                              |
| `/documentation`    | documentation                      |
| `/comments`         | comments                           |
| `/reglages`         | reglages                           |
| `/pdf`              | pdf_maker                          |
| (aucun)             | admin                              |

---

## Lancer la suite de tests

### Commande de base

```bash
cd ~/AI-Education-Suite

pytest fastApiProject/app/tests/ -q
```

### Redis

`REDIS_HOST=redis` (valeur du modèle `.env.example`) est un hostname Docker qui ne
résout **que depuis l'intérieur du réseau Docker**. Si vous lancez `pytest` directement depuis
votre machine hôte (pas dans un conteneur), ce hostname ne résout pas.

**C'est géré automatiquement** : `fastApiProject/app/tests/conftest.py` détecte que `redis` ne
résout pas et bascule seul sur `127.0.0.1` (le port 6379 est publié sur l'hôte par
`docker-compose.local.yml`). Aucune variable d'environnement à positionner à la main.

```bash
pytest fastApiProject/app/tests/ -q
```

**Vérification rapide en cas de lenteur suspecte** (si malgré le repli automatique la suite
reste anormalement lente, par exemple si une valeur `REDIS_HOST` explicite autre que `redis`
a été positionnée ailleurs et empêche le repli) :

```bash
getent hosts redis
```

Ne rien retourner est normal hors Docker (le repli automatique prend le relais). Si la lenteur
persiste malgré tout, assurez-vous que les conteneurs (`docker ps`) sont bien démarrés avant de
lancer les tests : une suite qui tourne sans Mongo/Redis accessibles peut aussi expliquer une
lenteur anormale ou des échecs en cascade.

### Isoler un fichier ou un test

```bash
pytest fastApiProject/app/tests/test_integration/test_csv_formateur_validation.py -v

pytest fastApiProject/app/tests/test_integration/test_csv_formateur_validation.py::TestValidationDesFormateursDansLApercu::test_traitement_avec_tous_les_formateurs_existants_renvoie_l_apercu -v
```

### Voir les logs applicatifs en direct

```bash
pytest <chemin> -v -s --log-cli-level=DEBUG
```

### Tests les plus lents (diagnostic de performance)

```bash
pytest fastApiProject/app/tests/ -q --durations=20
```

### Environnement de test

`APP_ENV=test` est défini avant les imports dans `conftest.py`, ce qui charge `.env.test`
(minimal : `APP_ENV=test`, `MONGO_DB=managia_test`) en plus des variables déjà présentes
dans `.env` (Redis, Mongo host, etc.).

---

## Débogage

### L'API ne répond pas

```bash
docker ps | grep api
docker logs api -f --tail 50

# Port déjà utilisé ?
lsof -i :8002

# Mongo/Redis démarrés ?
docker ps | grep -E "mongodb|redis"
```

### Problèmes de connexion base de données

```bash
docker logs mongodb -f --tail 50
docker exec mongodb sh -c 'mongosh --quiet -u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin "$MONGO_INITDB_DATABASE" --eval "db.getCollectionNames()"'
```

### Tests qui échouent

```bash
pytest fastApiProject/app/tests/ -vv -s      # verbeux + prints
pytest fastApiProject/app/tests/ -x           # stop au premier échec
pytest fastApiProject/app/tests/ --pdb        # debugger interactif
```

---

## Variables d'environnement

Le fichier `fastApiProject/.env` n'est pas versionné. Son modèle, `fastApiProject/.env.example`, liste toutes
les clés lues par l'API, avec un commentaire pour chacune.

```bash
cp fastApiProject/.env.example fastApiProject/.env   # puis remplir SECRET_KEY, MONGO_*, SUPERADMIN_*, EDEN_API_KEY
cp fastApiProject/.env .env                          # le compose local lit MONGO_* dans le .env de la racine
```

Le pas à pas complet, du clone à la première connexion, est dans [GETTING-STARTED.md](../GETTING-STARTED.md).

Il n'y a rien à basculer entre dev et prod : `app/core/config.py` charge les valeurs par couches, de la plus
forte à la plus faible :

1. les variables d'environnement du processus (`env_file` / `environment` de Docker, `export` du shell, CI) ;
2. le fichier `.env.<APP_ENV>` s'il existe (`.env.dev` ou `.env.prod`, facultatifs et non versionnés) ;
3. le fichier `.env`.

`APP_ENV` vaut `dev` par défaut. `HTTPS_ENABLED`, laissé vide, vaut `true` si `APP_ENV=prod`, `false` sinon.

Avec Docker, `env_file` n'est lu qu'à la création du conteneur : après avoir modifié `.env`, lancer
`docker compose -f docker-compose.local.yml up -d` (un simple `restart` ne relit pas le fichier).

---

## Commandes utiles

```bash
docker ps -a
docker logs -f <service>
docker exec <container> <commande>
docker compose -f docker-compose.local.yml down       # arrêter les services
docker compose -f docker-compose.local.yml down -v    # arrêter + supprimer les volumes (perte de données)
docker exec api env | grep -E "MONGO|REDIS"
```

Après un changement de dépendances du front (`package.json`), reconstruire le conteneur du front, car `node_modules` vit dans un volume anonyme de l'ancienne image :

```bash
docker compose -f docker-compose.local.yml -f docker-compose.dev.yml up -d --build -V reactapp
```

---
