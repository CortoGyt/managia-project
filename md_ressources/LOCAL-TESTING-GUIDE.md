# Local Development & Testing Guide

## Overview

Ce guide explique comment lancer et tester AI Education Suite en local.

---

## Démarrage rapide

### Option 1 : Stack complète avec Docker

```bash
cd ~/AI-Education-Suite

# Passer en mode dev (copie .env.dev -> .env, ajuste MONGO_HOST pour Docker)
./fastApiProject/scripts/switch-env.sh dev

# Démarrer tous les services
docker-compose -f docker-compose.local.yml up -d

# Vérifier le statut
docker ps
```

### Services disponibles

| Service        | Port hôte | Port conteneur | Notes                              |
|----------------|-----------|-----------------|-------------------------------------|
| React Frontend | 3000      | 3000            |                                      |
| FastAPI Backend| 8002      | 8000            | root_path=`/api`                    |
| MongoDB        | 27017     | 27017           | Replica set initialisé via `fastApiProject/scripts/init-mongodb-replica.sh` (transactions activées) |
| Redis          | 6379      | 6379            | Cache/session store                 |

Toutes les routes API sont servies sous le préfixe `/api` (`root_path="/api"` dans `main.py`).

### Health check

```bash
curl http://localhost:8002/api/
# {"message": "Welcome to Manag'IA API service", "status": "operational"}
```

Il n'y a pas d'endpoint `/api/health` dédié : le `GET /` racine sert de health check.

---

## Routes principales (préfixes montés dans `main.py`)

| Préfixe            | Router(s)                          |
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
| `/invoices`         | facture_pdf_maker                  |
| `/organismes`       | organismes, preferences            |
| `/models`           | models                             |
| `/usage`            | usage                              |
| `/stats`            | stats                              |
| `/documentation`    | documentation                      |
| `/comments`         | comments                           |
| `/pdf`              | pdf_maker                          |
| `/mail`             | mails                              |
| (aucun)             | admin                              |

---

## Lancer la suite de tests

### Commande de base

```bash
cd ~/AI-Education-Suite

pytest fastApiProject/app/tests/ -q
```

### Redis en local (hors Docker)

`REDIS_HOST=redis` (hérité de `.env.dev` via `switch-env.sh`) est un hostname Docker qui ne
résout **que depuis l'intérieur du réseau Docker**. Si vous lancez `pytest` directement depuis
votre machine hôte (pas dans un conteneur), ce hostname ne résout pas, et les appels au cache
Redis timeoutent silencieusement (fallback "proceeding without cache" après ~10-25s par
tentative) au lieu d'échouer immédiatement, ce qui peut faire passer la suite de tests de
~80s à plusieurs dizaines de minutes sans qu'aucun test n'échoue.

**Fix** : lancez pytest avec `REDIS_HOST=localhost` (le port 6379 est publié sur l'hôte par
`docker-compose.local.yml`) :

```bash
REDIS_HOST=localhost pytest fastApiProject/app/tests/ -q
```

**Vérification rapide en cas de lenteur suspecte** :

```bash
getent hosts redis
```

Si ça ne retourne rien, c'est ce problème. Assurez-vous aussi que les conteneurs
(`docker ps`) sont bien démarrés avant de lancer les tests : une suite qui tourne sans Mongo/
Redis accessibles peut aussi expliquer une lenteur anormale ou des échecs en cascade.

### Isoler un fichier ou un test

```bash
pytest fastApiProject/app/tests/test_integration/test_csv_formateur_validation.py -v

pytest fastApiProject/app/tests/test_integration/test_csv_formateur_validation.py::TestFormateursValidationInPreview::test_process_with_all_formateurs_existing_returns_preview -v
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
docker exec mongodb mongo managia --eval "db.getCollectionNames()"
```

### Tests qui échouent

```bash
pytest fastApiProject/app/tests/ -vv -s      # verbeux + prints
pytest fastApiProject/app/tests/ -x           # stop au premier échec
pytest fastApiProject/app/tests/ --pdb        # debugger interactif
```

---

## `switch-env.sh`

Situé dans `fastApiProject/scripts/switch-env.sh` (pas à la racine du projet) :

```bash
./fastApiProject/scripts/switch-env.sh dev    # copie .env.dev -> .env, ajuste MONGO_HOST pour Docker
./fastApiProject/scripts/switch-env.sh prod   # copie .env.prod -> .env
```

---

## Commandes utiles

```bash
docker ps -a
docker logs -f <service>
docker exec <container> <commande>
docker-compose -f docker-compose.local.yml down       # arrêter les services
docker-compose -f docker-compose.local.yml down -v    # arrêter + supprimer les volumes (perte de données)
docker exec api env | grep -E "MONGO|REDIS"
```

---

**Dernière mise à jour** : 11 septembre 2026
