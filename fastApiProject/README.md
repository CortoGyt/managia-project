![AI EXPLORER](/reactapp/public/aiexplorerwhite.png)

# AI Explorer - API FastAPI

L'API **FastAPI** est le cœur de la plateforme : elle authentifie les utilisateurs, applique les droits de chaque rôle, appelle les modèles d'IA (via EdenAI), tient le budget et la consommation, émet les factures et stocke tout dans MongoDB. Le projet général est présenté dans le [README racine](../README.md).

## Comment une requête est traitée

```
nginx ──► main.py ──► endpoint (app/api/endpoints)
                        ├─ dépendances : jeton de session et droits (app/api/dependencies.py, exiger_roles)
                        └─ service (app/services) : la logique métier
                              └─ crud (app/crud) : l'accès à MongoDB, une classe par collection
```

Les données qui entrent et sortent sont décrites par des modèles **Pydantic** (`app/models`) : l'API refuse tout ce qui ne respecte pas le type attendu. Les endpoints restent fins : ils lisent la requête, appellent un service et renvoient la réponse.

## Organisation de `app/`

| Dossier | Rôle |
|---|---|
| `api/` | Endpoints, classés par fonctionnalité (`endpoints/`), dépendances communes (`dependencies.py`) et middleware (préférences de l'organisme). |
| `auth/` | Jetons de session (`oauth2.py`). |
| `connector/` | Connexion MongoDB (`connectorBDD.py`), client EdenAI (`eden_client.py`) et fichiers de configuration JSON (catalogue de modèles d'IA, liens de documentation, organismes de départ). |
| `core/` | Réglages (`config.py`), sécurité, cache Redis, journaux, limitation de débit, gestion des erreurs, traces d'audit. |
| `crud/` | Accès aux données : une classe par collection MongoDB. |
| `models/` | Modèles Pydantic des données échangées et stockées. |
| `services/` | Logique métier : sessions, groupes, utilisateurs, import CSV, budget, consommation, facturation, génération d'images, de vidéos et de textes… |
| `factory/` | Fabrication des appels aux modèles d'IA (une description par type de modèle). |
| `utils/` | Outils : dates, identifiants MongoDB, monnaie, calcul et PDF des factures (`facture/`). |
| `tests/` | Les tests (voir [leur README](app/tests/README.md)). |

Le dossier `scripts/` contient les scripts d'exploitation et de développement. Lire l'en-tête de chaque script avant
de l'exécuter : certains modifient la base.

| Script | Rôle | Lancé par |
|---|---|---|
| `init-mongodb-replica.sh` | Initialise le replica set de MongoDB. | Le service Docker `mongo-init`, au démarrage. |
| `mongo-backup.sh` | Sauvegarde quotidienne de la base de production (copie de référence ; le serveur exécute `~/backups/mongo-backup.sh`, à garder identique). | Le cron du serveur. |
| `rapatrier-sauvegarde.sh` | Rapatrie la dernière sauvegarde du serveur sur le poste de travail, hors du dépôt. | `~/.bashrc` du poste (une fois par jour), ou à la main. |
| `reproduire-ci.sh` | Reproduit la CI sur le poste : MongoDB jetable en replica set (port 27018), puis toute la suite de tests. | À la main. |
| `semer_consommation_facturation.py` | Sème ou supprime de la consommation **fictive** pour tester la facturation mensuelle. Jamais en production. | À la main. |
| `generate_signup_link.py` | Génère un lien d'inscription ou de réinitialisation de mot de passe pour un compte. | À la main. |

Voir aussi `md_ressources/MAINTENANCE-PROCEDURES.md` pour les sauvegardes.

## Démarrage

L'API se lance avec le reste de l'application, par Docker (voir le [README racine](../README.md) et le [guide local](../md_ressources/LOCAL-TESTING-GUIDE.md)) :

```bash
cp fastApiProject/.env.example fastApiProject/.env     # une seule fois, puis remplir les valeurs
docker compose -f docker-compose.local.yml up -d
```

- En local, l'API répond sur `http://localhost:8002` (port 8000 dans le conteneur). Contrôle : `curl http://localhost:8002/health` (200 quand MongoDB répond, 503 sinon).
- L'image est construite par `Dockerfileapi` (Python 3.11) ; le serveur est `uvicorn main:app`.
- MongoDB doit être un **replica set** (les transactions en ont besoin) : le service `mongo-init` s'en charge dans Docker.

## Configuration

Les variables d'environnement se règlent dans `fastApiProject/.env`, jamais versionné. Le modèle `.env.example` décrit chaque variable. Les plus importantes : `SECRET_KEY`, `MONGO_USERNAME`, `MONGO_PASSWORD`, `MONGO_DB`, `SUPERADMIN_EMAIL` et `SUPERADMIN_PASSWORD` (compte créé au démarrage), `EDEN_API_KEY`.

Tant que `MAIL_ENABLED` n'est pas à `true`, aucun mail n'est envoyé, même avec des clés AWS : les mails sont écrits dans `logs/mail_dry_run` et l'API renvoie à l'administrateur le lien d'activation à transmettre (`activation_path`, ou `activation_links` pour un import CSV). Pour l'envoi réel : `MAIL_ENABLED=true`, clés AWS SES renseignées et domaine d'envoi vérifié.

## Journaux

Les journaux, traces d'audit comprises, sont écrits dans `logs/app.log`. Le fichier tourne chaque jour à minuit (UTC) et les fichiers datés (`app.log.AAAA-MM-JJ`) sont conservés 183 jours, soit six mois.

## Tests

Depuis `fastApiProject/` :

```bash
python -m pytest app/tests -q
```

La suite efface la base de test : lire d'abord [le README des tests](app/tests/README.md).

## Technologies

[`FastAPI`](https://github.com/fastapi/fastapi), [`Pydantic`](https://github.com/pydantic/pydantic), [`PyJWT`](https://pyjwt.readthedocs.io), [`bcrypt`](https://pypi.org/project/bcrypt/), [`PyMongo`](https://github.com/mongodb/mongo-python-driver), [`Redis`](https://redis.io), [`WeasyPrint`](https://weasyprint.org) (factures PDF).
