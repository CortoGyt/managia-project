<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./reactapp/public/aiexplorerwhite.png">
  <img alt="AI EXPLORER" src="./reactapp/public/aiexplorerblack.png">
</picture>

**AI Explorer** est une plateforme de formation à l'intelligence artificielle générative. Elle a été conçue dans le cadre de la Chaire de recherche Managia de l'[ISEN](https://isen-brest.fr), en collaboration avec [Polaria](https://polaria.ai) et [Strate](https://www.strate.design).

Elle répond à un besoin simple, du côté du formateur comme du côté du formé : se connecter vite, sans friction, et accéder à plusieurs modèles d'IA pour créer du texte, des images et des vidéos.

## Ce que fait l'application

- **Génération** : conversation (texte), images, vidéos et comparaison de modèles. Tous les modèles passent par le fournisseur [EdenAI](https://www.edenai.co).
- **Organisation de la formation** : organismes, groupes, sessions, et templates de session que l'on peut cloner. Création d'utilisateurs un par un ou par import CSV, avec un lien d'activation par utilisateur (envoyé par mail ou transmis par l'administrateur).
- **Droits par rôle** : SuperAdmin, Admin, Formateur et Formé. Les droits par page sont définis dans `reactapp/lib/roles` et les droits par route dans `fastApiProject/app/api/dependencies.py` (`exiger_roles`).
- **Budget et consommation** : plafond mensuel par organisme, registre de consommation, facturation (le SuperAdmin émet les factures, l'Admin les reçoit) avec factures au format PDF.
- **Support** : documentation (liens utiles), commentaires des utilisateurs, sessions actives.

## Architecture

```
Navigateur ──► nginx (ports 80 et 443)
                 ├──► reactapp   (Next.js : pages du site)
                 └──► fastapi    (API, préfixe /api)
                        ├──► MongoDB (replica set)
                        ├──► Redis (cache, compteurs)
                        ├──► EdenAI (modèles d'IA)
                        └──► AWS SES (mails, facultatif)
uptime-kuma : supervision, accessible uniquement par un tunnel SSH
```

Le front et l'API partagent la même origine grâce à nginx. Les services sont décrits dans `docker-compose.yml` : `mongodb`, `mongo-init` (initialise le replica set), `fastapi`, `redis`, `reactapp`, `nginx` et `uptime-kuma`.

### Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `fastApiProject/` | L'API : `main.py`, `app/` (`api`, `auth`, `connector`, `core`, `crud`, `factory`, `models`, `services`, `utils`, `tests`), `scripts/`. Voir son [README](./fastApiProject/README.md). |
| `reactapp/` | Le front Next.js : `src/app` (pages), `components`, `hooks`, `lib`, `services`, `schema`, `types`. Voir son [README](./reactapp/README.md). |
| `nginx/` | Configuration du serveur web et des en-têtes de sécurité. |
| `md_ressources/` | Guides d'exploitation et de développement. |
| `.github/workflows/` | CI (`ci.yml`) et déploiement en production (`deployment_prod.yml`). |
| Racine | `docker-compose.yml` (production), `docker-compose.local.yml` et `docker-compose.dev.yml` (développement), `.pre-commit-config.yaml` et `.secrets.baseline` (contrôles avant commit). |

### Technologies

- **Front** : Next.js 16, React 19, TypeScript, Tailwind CSS, shadcn/ui.
- **Back** : FastAPI, Pydantic, authentification OAuth2 avec jetons JWT (PyJWT), bcrypt, WeasyPrint (factures PDF).
- **Données** : MongoDB, Redis.
- **Exploitation** : Docker Compose, nginx, GitHub Actions, AWS EC2.

## Démarrage en local

**Première installation : suivez [GETTING-STARTED.md](./GETTING-STARTED.md)**, du clone à la première connexion puis aux tests.

Prérequis : Docker et Docker Compose.

```bash
# 1. Préparer les variables d'environnement (une seule fois), puis remplir les valeurs
cp fastApiProject/.env.example fastApiProject/.env
cp fastApiProject/.env .env   # le compose lit les variables MONGO_* à la racine

# 2. Démarrer l'application
docker compose -f docker-compose.local.yml up -d

# 3. Ou, à la place de l'étape 2 : démarrer avec le rechargement à chaud du front (hot reload)
docker compose -f docker-compose.local.yml -f docker-compose.dev.yml up -d
```

- Les fichiers `.env` ne sont jamais versionnés. Le modèle `.env.example` décrit chaque variable.
- Le compte SuperAdmin décrit par `SUPERADMIN_EMAIL` et `SUPERADMIN_PASSWORD` est créé au démarrage de l'API s'il n'existe pas encore.
- Tant que `MAIL_ENABLED` n'est pas à `true`, aucun mail n'est envoyé : les mails sont écrits dans le dossier `logs/mail_dry_run` de l'API (variable `MAIL_DRYRUN_DIR`) et l'API renvoie à l'administrateur le lien d'activation à transmettre.
- Une fois démarré, le site est sur http://localhost:3000 et l'API répond sur http://localhost:8002/api/health.
- Les services, les ports, le dépannage et la liste complète des variables sont dans [LOCAL-TESTING-GUIDE.md](./md_ressources/LOCAL-TESTING-GUIDE.md).

## Tests et qualité

- **API** : `pip install -r fastApiProject/requirements-dev.txt` dans un environnement virtuel (Python 3.11 ou plus récent), puis `pytest fastApiProject/app/tests/ -q`. Attention, la suite efface la base de test ; lire d'abord le [README des tests](./fastApiProject/app/tests/README.md) et la section Redis du guide de test local.
- **Contrôles avant commit** : `pre-commit run --all-files` (ruff, détection de secrets, fins de ligne). Voir [PRECOMMIT-SECRETS-README.md](./md_ressources/PRECOMMIT-SECRETS-README.md).
- **Front** (depuis `reactapp/`) : `npm test` (Vitest et Testing Library), `npx tsc --noEmit`, `npm run lint` et `npm run build`.
- **Intégration continue** : `.github/workflows/ci.yml` lance à chaque push les contrôles pre-commit, la suite de tests de l'API, puis pour le front les types, le lint, les tests et le build.

## Déploiement

Deux branches : `dev` (travail courant) et `prod` (production). Le déploiement se fait en poussant `dev` sur `prod`, une fois la CI verte :

```bash
git push origin dev:prod
```

Le workflow `deployment_prod.yml` redéploie alors les conteneurs sur le serveur EC2. Sur le serveur, lancer `docker builder prune -f` avant et après chaque déploiement (le déploiement exige 5 Go libres). Les vérifications après déploiement, les sauvegardes et le dépannage sont dans [MAINTENANCE-PROCEDURES.md](./md_ressources/MAINTENANCE-PROCEDURES.md).

## Conventions de code

- **Noms en français** : fonctions en `snake_case` sans accents côté Python, en `camelCase` sans accents côté front, avec un verbe à l'infinitif en tête (`obtenir_`, `creer_`, `mettre_a_jour_`, `supprimer_`, `verifier_`) ; booléens en `est_` ou `a_`. Mots gardés tels quels : `template`, `token`, `session`, `audit`, `csv`, `pdf`.
- **Exceptions à cette règle** : méthodes spéciales (`__init__`…), fonctions de test (`test_…`), hooks (`use…`), composants React, noms imposés par une bibliothèque, noms de collections et de champs MongoDB, variables d'environnement et **URL des routes de l'API, qui restent en anglais** (c'est le contrat entre le front, l'API et nginx).
- **Interface et journaux** : tout est en français, avec vouvoiement.
- **Style Python** : boucles `for` explicites plutôt que listes en compréhension ; imports toujours en haut du fichier.
- **Commits** : un message d'une ligne, claire, en français, sans préfixe générique (voir [CONTRIBUTING.md](./md_ressources/CONTRIBUTING.md)).

## Documentation

| Besoin | Document |
|---|---|
| Première installation, du clone à la première connexion | [GETTING-STARTED.md](./GETTING-STARTED.md) |
| Lancer et tester en local, variables d'environnement | [LOCAL-TESTING-GUIDE.md](./md_ressources/LOCAL-TESTING-GUIDE.md) |
| Exploitation : vérifications, sauvegardes, dépannage | [MAINTENANCE-PROCEDURES.md](./md_ressources/MAINTENANCE-PROCEDURES.md) |
| Nom de domaine et HTTPS | [DOMAIN-SSL-SETUP.md](./md_ressources/DOMAIN-SSL-SETUP.md) |
| Hooks pre-commit et détection de secrets | [PRECOMMIT-SECRETS-README.md](./md_ressources/PRECOMMIT-SECRETS-README.md) |
| Contribuer au code | [CONTRIBUTING.md](./md_ressources/CONTRIBUTING.md) |
| Identifiants MongoDB (conversion, pièges) | [ID_STANDARDIZATION_GUIDE.md](./fastApiProject/app/utils/ID_STANDARDIZATION_GUIDE.md) |

L'index complet est dans [md_ressources/README.md](./md_ressources/README.md).

## Limites connues

- Le site est servi en HTTP : le certificat et le nom de domaine ne sont pas encore en place (voir DOMAIN-SSL-SETUP.md). L'adresse du serveur apparaît en dur à six endroits, à changer ensemble le jour du nom de domaine.
- Le disque du serveur est petit : nettoyer le cache de build Docker avant et après chaque déploiement.
- Les sauvegardes de MongoDB (script `fastApiProject/scripts/mongo-backup.sh`, tous les jours à 2 h, 14 jours conservés) restent sur le disque du serveur. Un échec est signalé au SuperAdmin par une cloche dans l'application (page `/sauvegardes`), sans alerte extérieure (mail ou autre).
- Les tests du front couvrent la logique des droits par page, la gestion des utilisateurs et l'import CSV ; les autres pages ne sont contrôlées que par `tsc`, `eslint`, le build et un parcours manuel.
- La bibliothèque `react-query` est en version 3 ; une migration vers `@tanstack/react-query` reste à décider.
