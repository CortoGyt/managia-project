# Premiers pas

Ce guide va du clone du dépôt à la première connexion, puis aux tests. Il suit un ordre précis : faites les étapes dans l'ordre, sans en sauter.

Durée : environ 30 minutes, dont 15 à 20 minutes de construction des images au premier démarrage.

---

## 1. Prérequis

| Outil | Version | Rôle |
|---|---|---|
| git | récente | Récupérer le dépôt |
| Docker et Docker Compose v2 | Docker 24 ou plus récent | Faire tourner l'application (`docker compose`, sans tiret) |
| Python | 3.11 ou plus récent | Seulement pour lancer les tests en dehors de Docker |

**Sous Windows**, utilisez WSL (Ubuntu) avec Docker Desktop, et travaillez dans le système de fichiers Linux de WSL (`~/…`), pas dans `/mnt/c/…` : c'est beaucoup plus rapide et cela évite des problèmes de droits.

Node.js n'est pas nécessaire : le front est construit dans Docker.

---

## 2. Récupérer le dépôt

Le dépôt est privé : GitHub demande une authentification. Utilisez un jeton d'accès personnel (GitHub, Settings, Developer settings, Personal access tokens) à la place du mot de passe, ou une clé SSH.

```bash
git clone https://github.com/CortoGyt/managia-project.git
cd managia-project
```

---

## 3. Remplir les variables d'environnement

```bash
cp fastApiProject/.env.example fastApiProject/.env
```

Ouvrez `fastApiProject/.env` et renseignez au minimum :

| Variable | Quoi mettre |
|---|---|
| `SECRET_KEY` | Une valeur aléatoire : `openssl rand -hex 32` |
| `MONGO_USERNAME`, `MONGO_PASSWORD` | Identifiants de la base locale, à votre choix |
| `MONGO_DB` | Nom de la base, par exemple `managia` (ne pas terminer par `_test`, nom réservé aux tests) |
| `SUPERADMIN_EMAIL`, `SUPERADMIN_PASSWORD` | Le compte avec lequel vous vous connecterez la première fois |
| `EDEN_API_KEY` | Votre clé API EdenAI (compte sur [edenai.co](https://www.edenai.co)). **Obligatoire** : sans elle, l'API ne démarre pas |

Les autres valeurs du modèle conviennent pour le local.

Écrivez les valeurs **sans guillemets** (`SUPERADMIN_PASSWORD=monmotdepasse`) : Docker garde les guillemets tels quels, et ils feraient partie du mot de passe.

Copiez ensuite ce fichier à la racine du dépôt :

```bash
cp fastApiProject/.env .env
```

Les deux fichiers sont nécessaires : `docker-compose.local.yml` lit `MONGO_USERNAME`, `MONGO_PASSWORD` et `MONGO_DB` dans le `.env` de la racine pour créer la base, et l'API lit `fastApiProject/.env`. Si vous modifiez l'un, modifiez l'autre.

Aucun de ces fichiers n'est versionné.

---

## 4. Démarrer l'application

```bash
docker compose -f docker-compose.local.yml up -d
```

Le premier démarrage construit les images de l'API et du front : comptez 15 à 20 minutes. Les suivants prennent quelques secondes.

Vérifiez l'état des services :

```bash
docker ps -a --format "table {{.Names}}\t{{.Status}}"
curl http://localhost:8002/api/health
```

Attendu :

- `mongodb` et `redis` : `Up (healthy)` ; `api` et `react` : `Up` ;
- `mongo-keyfile` et `mongo-init` : `Exited (0)`. C'est normal : le premier génère la clé de la base, le second initialise le replica set, puis ils s'arrêtent ;
- la réponse de l'API : `{"status":"healthy","services":{"mongodb":"connected"}}`.

---

## 5. Première connexion

Le compte SuperAdmin de votre `.env` est créé automatiquement au démarrage de l'API. Ouvrez http://localhost:3000 et connectez-vous avec `SUPERADMIN_EMAIL` et `SUPERADMIN_PASSWORD`.

Pour prendre l'application en main :

1. créez un **organisme** ;
2. créez un **groupe** dans cet organisme ;
3. créez un **utilisateur**. Tant que `MAIL_ENABLED=false`, aucun mail n'est envoyé : le lien d'activation s'affiche à l'écran, à transmettre vous-même à l'utilisateur.

Le SuperAdmin n'est créé que s'il n'existe pas encore. Si vous changez `SUPERADMIN_PASSWORD` après le premier démarrage, le compte existant garde son ancien mot de passe.

---

## 6. Lancer les tests

Les tests de l'API tournent sur votre poste, en dehors de Docker, mais ont besoin de MongoDB et de Redis : laissez l'application démarrée.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r fastApiProject/requirements-dev.txt
pytest fastApiProject/app/tests/ -q
```

`requirements-dev.txt` contient les dépendances de l'API et celles des tests (pytest…). N'installez pas pytest avec `apt` : il doit être dans l'environnement virtuel.

Les tests utilisent une base séparée, terminée par `_test`, qu'ils vident : vos données locales ne sont pas touchées. Résultat attendu : tous les tests passent, en 2 à 3 minutes.

Les tests des factures PDF ont besoin des bibliothèques système de WeasyPrint. Sans elles, ces tests sont ignorés (et non en échec). Sous Ubuntu :

```bash
sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0
```

Pour la suite (contrôles avant commit, conventions, branches), voir [CONTRIBUTING.md](./md_ressources/CONTRIBUTING.md) et le [README des tests](./fastApiProject/app/tests/README.md).

---

## 7. Arrêter et relancer

```bash
docker compose -f docker-compose.local.yml down      # arrête, les données sont conservées
docker compose -f docker-compose.local.yml up -d     # relance
```

`docker compose -f docker-compose.local.yml down -v` supprime aussi les volumes : la base, la clé et le cache Redis repartent de zéro, et le SuperAdmin est recréé au démarrage suivant.

---

## En cas de problème

| Symptôme | Cause et solution |
|---|---|
| `mongodb` s'arrête au démarrage | Regarder `docker logs mongodb`. Si la base a été créée avec une version plus récente de MongoDB (installation antérieure au 30/11/2026, qui utilisait `mongo:latest`), repartir d'une base vide : `down -v` puis `up -d`. |
| La connexion échoue et le navigateur parle de CORS | C'est souvent une erreur 500 de l'API (une réponse d'erreur part sans en-têtes CORS). La vraie cause est dans `docker logs api`. |
| Une modification du `.env` n'a aucun effet | Le `.env` n'est lu qu'à la création des conteneurs : `docker compose -f docker-compose.local.yml up -d --force-recreate`. Un simple `restart` ne suffit pas. |
| `api` s'arrête au démarrage (`Exited (1)`) avec `La clé API EdenAI est requise.` | `EDEN_API_KEY` est vide. La renseigner dans les deux `.env`, puis `docker compose -f docker-compose.local.yml up -d --force-recreate fastapi`. |
| `no such service: api` | Dans les commandes `docker compose`, le service de l'API s'appelle `fastapi` (le conteneur, lui, s'appelle `api`). |
| Les tests sont très lents | Vérifier que `mongodb` et `redis` tournent (`docker ps`). Voir aussi la section Redis de [LOCAL-TESTING-GUIDE.md](./md_ressources/LOCAL-TESTING-GUIDE.md). |

Pour aller plus loin : [LOCAL-TESTING-GUIDE.md](./md_ressources/LOCAL-TESTING-GUIDE.md) (services, ports, routes, débogage) et le [README](./README.md) (architecture, conventions, déploiement).
