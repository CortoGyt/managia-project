# Premiers pas

Ce guide va du clone du dépôt à la première connexion, puis aux tests. Faites les étapes dans l'ordre, sans en sauter.

Durée : environ 30 minutes, dont 15 à 20 minutes de construction des images au premier démarrage.

**En résumé :** l'application (API, front, base, cache) tourne entièrement dans Docker, qui installe lui-même les dépendances dans ses images. L'environnement Python de l'étape 3 sert au travail de développement sur votre poste : éditeur, contrôles avant commit et tests.

---

## 1. Prérequis

| Outil | Version | Rôle |
|---|---|---|
| git | récente | Récupérer le dépôt |
| Docker et Docker Compose v2 | Docker 24 ou plus récent | Faire tourner l'application (`docker compose`, sans tiret) |
| Python, avec le module `venv` | 3.11 ou plus récent | Environnement de développement : éditeur, contrôles avant commit, tests |

**Sous Windows**, utilisez WSL (Ubuntu) avec Docker Desktop, et travaillez dans le système de fichiers Linux de WSL (`~/…`), pas dans `/mnt/c/…` : c'est beaucoup plus rapide et cela évite des problèmes de droits.

Node.js n'est pas nécessaire pour faire tourner l'application : le front est construit dans Docker. Il ne sert qu'à lancer les tests du front sur votre poste (Node 22, la version de la CI et des images Docker ; voir l'étape 7).

**Ports utilisés** sur votre poste : `3000` (front), `8002` (API), `27017` (MongoDB) et `6379` (Redis). Ils doivent être libres : un MongoDB ou un Redis déjà installé sur la machine (ou dans un autre projet Docker) bloque le démarrage. Voir « En cas de problème ».

---

## 2. Récupérer le dépôt

Le dépôt est privé : GitHub demande une authentification. Utilisez un jeton d'accès personnel (GitHub, Settings, Developer settings, Personal access tokens) à la place du mot de passe, ou une clé SSH.

```bash
git clone https://github.com/CortoGyt/managia-project.git
cd managia-project
```

---

## 3. Préparer l'environnement Python

Docker n'en a pas besoin pour faire tourner l'application. Il sert sur votre poste : l'éditeur y trouve les bibliothèques (imports reconnus, autocomplétion), et il contient les outils des contrôles avant commit et des tests.

À la racine du dépôt, une seule fois :

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r fastApiProject/requirements-dev.txt
```

`requirements-dev.txt` contient les dépendances de l'API et celles des outils de développement (pytest…). N'installez pas pytest avec `apt` : il doit être dans l'environnement virtuel. Le dossier `.venv` n'est pas versionné.

Si `python3 -m venv` échoue avec un message sur `ensurepip`, installez le module : `sudo apt install python3-venv` (Ubuntu), puis recommencez.

Dans chaque nouveau terminal, réactivez l'environnement avec `source .venv/bin/activate` (le prompt commence alors par `(.venv)`). Dans votre éditeur, choisissez `.venv/bin/python` comme interpréteur.

Les tests des factures PDF ont aussi besoin des bibliothèques système de WeasyPrint. Sans elles, ces tests sont ignorés (`skipped`) et pytest affiche un avertissement. Sous Ubuntu :

```bash
sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0
```

---

## 4. Remplir les variables d'environnement

```bash
cp fastApiProject/.env.example fastApiProject/.env
```

Ouvrez `fastApiProject/.env` et renseignez au minimum :

| Variable | Quoi mettre |
|---|---|
| `SECRET_KEY` | Une valeur aléatoire : `openssl rand -hex 32` |
| `SUPERADMIN_EMAIL` | L'adresse avec laquelle vous vous connecterez la première fois |
| `SUPERADMIN_PASSWORD` | Son mot de passe. **Il doit respecter la règle de l'application** (voir ci-dessous) |
| `MONGO_USERNAME`, `MONGO_PASSWORD` | Identifiants de la base locale, à votre choix |
| `MONGO_DB` | Nom de la base, par exemple `managia` (ne pas terminer par `_test`, nom réservé aux tests) |
| `EDEN_API_KEY` | Votre clé API EdenAI (compte sur [edenai.co](https://www.edenai.co)). **Obligatoire** : sans elle, l'API ne démarre pas |

Les autres valeurs du modèle conviennent pour le local.

**Règle des mots de passe de l'application** (SuperAdmin compris) :

- de 6 à 128 caractères ;
- au moins une majuscule ;
- au moins une minuscule ;
- au moins un chiffre.

Par exemple `Bienvenue2026`. Si `SUPERADMIN_PASSWORD` ne respecte pas cette règle, l'API ne crée pas le compte et l'écrit dans ses journaux (`docker logs api`) : corrigez-le puis recréez l'API (voir « En cas de problème »). Une fois le compte créé, changer `SUPERADMIN_PASSWORD` n'a plus aucun effet sur lui.

Écrivez les valeurs **sans guillemets** (`SUPERADMIN_PASSWORD=Bienvenue2026`) : Docker garde les guillemets tels quels, et ils feraient partie du mot de passe.

Copiez ensuite ce fichier à la racine du dépôt :

```bash
cp fastApiProject/.env .env
```

Les deux fichiers sont nécessaires : `docker-compose.local.yml` lit `MONGO_USERNAME`, `MONGO_PASSWORD` et `MONGO_DB` dans le `.env` de la racine pour créer la base, et l'API lit `fastApiProject/.env`. Si vous modifiez l'un, recopiez-le dans l'autre.

Aucun de ces fichiers n'est versionné.

---

## 5. Démarrer l'application

```bash
docker compose -f docker-compose.local.yml up -d
```

Le premier démarrage construit les images de l'API et du front (Docker y installe les dépendances) : comptez 15 à 20 minutes. Les suivants prennent quelques secondes.

Vérifiez l'état des services :

```bash
docker ps -a --format "table {{.Names}}\t{{.Status}}"
curl http://localhost:8002/api/health
```

Attendu :

- `mongodb` et `redis` : `Up (healthy)` ; `api` et `react` : `Up` ;
- `mongo-keyfile` et `mongo-init` : `Exited (0)`. C'est normal : le premier génère la clé de la base, le second initialise le replica set, puis ils s'arrêtent ;
- la réponse de l'API : `{"status":"healthy","services":{"mongodb":"connected"}}`.

Si `api` est en `Exited`, la cause est dans `docker logs api` (voir « En cas de problème »).

---

## 6. Première connexion

Le compte SuperAdmin de votre `.env` est créé automatiquement au démarrage de l'API. Ouvrez http://localhost:3000 et connectez-vous avec `SUPERADMIN_EMAIL` et `SUPERADMIN_PASSWORD`.

Pour prendre l'application en main :

1. créez un **organisme** ;
2. créez un **groupe** dans cet organisme ;
3. créez un **utilisateur**. Tant que `MAIL_ENABLED=false`, aucun mail n'est envoyé : le lien d'activation s'affiche à l'écran, à transmettre vous-même à l'utilisateur.

Pour essayer ce lien vous-même, **ouvrez-le dans une fenêtre de navigation privée** : dans la fenêtre normale, vous êtes toujours connecté en SuperAdmin, et le navigateur garde cette session. Le mot de passe choisi sur la page d'activation suit la même règle (6 caractères au moins, une majuscule, une minuscule, un chiffre).

---

## 7. Lancer les tests

Les tests de l'API tournent sur votre poste, dans l'environnement Python de l'étape 3, mais ont besoin de MongoDB et de Redis : laissez l'application démarrée.

```bash
source .venv/bin/activate      # si l'environnement n'est pas déjà actif
pytest fastApiProject/app/tests/ -q
```

Les tests utilisent une base séparée, terminée par `_test`, qu'ils vident : vos données locales ne sont pas touchées.

Résultat attendu : tous les tests passent (`passed`), sans avertissement, en 2 à 4 minutes selon la machine.

Pour lancer un seul fichier pendant le travail :

```bash
pytest fastApiProject/app/tests/test_integration/test_sessions_cloture.py -v
```

### Tests du front

Ils tournent sur votre poste avec Node 22 (sans Docker ni base) :

```bash
cd reactapp
npm ci            # la première fois, et après chaque changement de package-lock.json
npm test          # toute la suite (vitest), environ 25 secondes
npx vitest run components/prompt/PromptForm.test.tsx   # un seul fichier
npx tsc --noEmit && npm run lint                        # types et lint, comme la CI
```

### Mesurer la couverture du back

`pytest-cov` n'est pas dans `requirements-dev.txt` : installez-le dans l'environnement virtuel le jour où vous en avez besoin.

```bash
pip install pytest-cov
pytest fastApiProject/app/tests/ -q --cov=fastApiProject/app --cov-report=term-missing:skip-covered
```

Le fichier `.coverage` créé à la racine est ignoré par git.

Pour la suite (contrôles avant commit, conventions, branches), voir [CONTRIBUTING.md](./md_ressources/CONTRIBUTING.md) et le [README des tests](./fastApiProject/app/tests/README.md).

---

## 8. Arrêter et relancer

```bash
docker compose -f docker-compose.local.yml down      # arrête, les données sont conservées
docker compose -f docker-compose.local.yml up -d     # relance
```

`docker compose -f docker-compose.local.yml down -v` supprime aussi les volumes : la base, la clé et le cache Redis repartent de zéro, et le SuperAdmin est recréé au démarrage suivant avec les valeurs du `.env`.

---

## En cas de problème

| Symptôme | Cause et solution |
|---|---|
| `port is already allocated` ou `address already in use` au démarrage | Un autre programme utilise l'un des ports (souvent `27017` : un MongoDB installé sur la machine, ou sous Windows avec WSL). Trouver lequel : `sudo ss -ltnp \| grep 27017` et `docker ps`. L'arrêter (`sudo systemctl stop mongod`, `docker stop <conteneur>`, ou le service « MongoDB Server » de Windows), puis relancer `up -d`. |
| `api` s'arrête au démarrage (`Exited (1)`) avec `La clé API EdenAI est requise.` | `EDEN_API_KEY` est vide. La renseigner dans les deux `.env`, puis `docker compose -f docker-compose.local.yml up -d --force-recreate fastapi`. |
| `docker logs api` affiche `SUPERADMIN_PASSWORD refusé` | Le mot de passe ne respecte pas la règle (section 4) : aucun compte n'a été créé. Le corriger dans les deux `.env`, puis `docker compose -f docker-compose.local.yml up -d --force-recreate fastapi`. |
| « Identifiant ou mot de passe incorrect » à la première connexion | Le SuperAdmin a été créé avec une ancienne valeur de `SUPERADMIN_PASSWORD` (par exemple un mot de passe qui ne respectait pas la règle, corrigé ensuite). Sur une installation neuve, le plus simple : `down -v` puis `up -d`. Pour garder la base : supprimer le compte par son email (commande ci-dessous), puis `up -d --force-recreate fastapi`. |
| Une modification du `.env` n'a aucun effet | Le `.env` n'est lu qu'à la création des conteneurs : `docker compose -f docker-compose.local.yml up -d --force-recreate`. Un simple `restart` ne suffit pas. Pour voir ce que l'API a reçu : `docker exec api printenv SUPERADMIN_EMAIL`. |
| La connexion échoue et le navigateur parle de CORS | C'est souvent une erreur 500 de l'API (une réponse d'erreur part sans en-têtes CORS). La vraie cause est dans `docker logs api`. C'est généralement qu'une variable d'environnement manque.|
| `mongodb` s'arrête au démarrage | Regarder `docker logs mongodb`. Si la base a été créée avec une version plus récente de MongoDB (installation antérieure au 30/11/2026, qui utilisait `mongo:latest`), repartir d'une base vide : `down -v` puis `up -d`. |
| `no such service: api` | Dans les commandes `docker compose`, le service de l'API s'appelle `fastapi` (le conteneur, lui, s'appelle `api`). |
| Les tests sont très lents | Vérifier que `mongodb` et `redis` tournent (`docker ps`). Voir aussi la section Redis de [LOCAL-TESTING-GUIDE.md](./md_ressources/LOCAL-TESTING-GUIDE.md). |

Supprimer le SuperAdmin pour qu'il soit recréé (remplacez l'adresse) :

```bash
docker exec mongodb sh -c 'mongosh --quiet -u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin "$MONGO_INITDB_DATABASE" --eval "printjson(db.users_db.deleteOne({email: \"admin@exemple.fr\"}))"'
docker compose -f docker-compose.local.yml up -d --force-recreate fastapi
```

La réponse doit contenir `deletedCount: 1`.

Pour aller plus loin : [LOCAL-TESTING-GUIDE.md](./md_ressources/LOCAL-TESTING-GUIDE.md) (services, ports, routes, débogage) et le [README](./README.md) (architecture, conventions, déploiement).
