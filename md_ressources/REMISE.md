# Remise du projet

Ce document s'adresse à l'équipe qui reprend ManagIA (AI Explorer). Elle reçoit **le dépôt seul** et monte sa
propre infrastructure : son serveur, ses comptes et une base de données vide. Rien de l'installation actuelle
(serveur, comptes, données) n'est transmis.

Il ne remplace pas les autres documents : il dit quoi lire, quoi créer, et ce qui a déjà été décidé.

État à la remise : branche `prod` = branche `dev` (commit `376f745`, 03/12/2026), 1236 tests du back au vert.

## 1. À lire en premier

| Ordre | Document | Pourquoi |
|---|---|---|
| 1 | [README.md](../README.md) | Ce que fait l'application, architecture, conventions de code, limites connues |
| 2 | [GETTING-STARTED.md](../GETTING-STARTED.md) | Installer en local, du clone à la première connexion (validé deux fois sur un poste neuf) |
| 3 | [CONTRIBUTING.md](CONTRIBUTING.md) | Branches, commits, tests, CI/CD |
| 4 | [MAINTENANCE-PROCEDURES.md](MAINTENANCE-PROCEDURES.md) | Exploitation du serveur : vérifications, sauvegardes, incidents |
| 5 | [DOMAIN-SSL-SETUP.md](DOMAIN-SSL-SETUP.md) | Nom de domaine et HTTPS (pas encore en place) |
| 6 | [PRECOMMIT-SECRETS-README.md](PRECOMMIT-SECRETS-README.md) | Hooks pre-commit et détection de secrets |

## 2. Ce que vous devez créer

### 2.1 Comptes

| Compte | Usage | Remarques |
|---|---|---|
| Dépôt GitHub | Code, CI (`ci.yml`) et déploiement (`deployment_prod.yml`) | Le dépôt est privé ; GitHub Actions doit être activé |
| EdenAI ([edenai.co](https://www.edenai.co)) | Tous les appels aux modèles d'IA (texte, image, vidéo) | **Obligatoire** : sans clé, l'API ne démarre pas. Le budget EdenAI est en dollars ; prévoir du crédit |
| Hébergeur (aujourd'hui AWS EC2) | Le serveur de production | Voir 2.2 |
| Nom de domaine | HTTPS, et donc envoi de mails | Facultatif au départ, mais nécessaire au HTTPS et au mail (voir 4.3) |
| AWS SES (facultatif) | Envoi des mails d'activation et de réinitialisation | Le mail est **désactivé** aujourd'hui (`MAIL_ENABLED=false`) : les liens s'affichent dans l'interface, à copier à la main |

### 2.2 Serveur de production

Ce que le déploiement automatique suppose, d'après `deployment_prod.yml` et `docker-compose.yml` :

- **Ubuntu avec Docker et Docker Compose v2**, utilisateur `ubuntu` (le nom est écrit dans le workflow).
- **Disque : 20 Go au minimum, plus si possible.** Le déploiement s'annule s'il reste moins de 5 Go libres, et
  une construction consomme environ 3 Go de cache : lancer `docker builder prune -f` avant et après chaque
  déploiement.
- **Le dépôt cloné dans `~/managia-project`**, sur la branche `prod`, et le serveur capable de faire `git pull`
  (clé de déploiement GitHub en lecture, par exemple).
- **Ports ouverts sur Internet : 80 (et 443 le jour du HTTPS) et 22 pour SSH**, à restreindre si possible. Tout le
  reste (API, front, MongoDB, Redis, Uptime Kuma) écoute uniquement en local ; Uptime Kuma s'ouvre par tunnel SSH
  (voir MAINTENANCE-PROCEDURES.md).
- **Deux fichiers `.env` sur le serveur, jamais dans le dépôt**, en droits `600` :
  - `~/managia-project/.env` : `MONGO_USERNAME`, `MONGO_PASSWORD`, `MONGO_DB`, lus par `docker-compose.yml` ;
  - `~/managia-project/fastApiProject/.env` : à partir de `fastApiProject/.env.example`. Le workflow y réécrit à
    chaque déploiement `EDEN_API_KEY`, `SECRET_KEY`, `SUPERADMIN_EMAIL`, `SUPERADMIN_PASSWORD`, `APP_ENV`,
    `HTTPS_ENABLED` et `ALLOWED_ORIGINS` ; toutes les autres valeurs (MongoDB, Redis, mail…) doivent y être
    renseignées à la main une fois.
- **La sauvegarde quotidienne de MongoDB** : copier `fastApiProject/scripts/mongo-backup.sh` dans
  `~/backups/mongo-backup.sh` et l'ajouter au `cron` de `ubuntu` (procédure dans MAINTENANCE-PROCEDURES.md).
  Les archives restent sur le disque du serveur et aucune alerte ne prévient d'un échec : à améliorer.
- **La rotation des journaux est déjà en place** : 6 mois de journaux de l'API, dans un volume Docker qui survit
  aux déploiements.

### 2.3 Secrets GitHub Actions

À créer dans les réglages du dépôt (*Settings → Secrets and variables → Actions*) :

| Secret | Contenu |
|---|---|
| `EC2_HOST` | Adresse du serveur |
| `EC2_HOST_KEY` | Empreinte SSH du serveur (`ssh-keyscan <adresse>`), pour refuser un serveur inconnu |
| `EC2_SSH_KEY` | Clé privée SSH de l'utilisateur `ubuntu` |
| `EDEN_API_KEY` | Clé API EdenAI |
| `SECRET_KEY_PROD` | Clé de signature des jetons de connexion (64 caractères aléatoires) |
| `SUPERADMIN_EMAIL` | Compte SuperAdmin créé au premier démarrage |
| `SUPERADMIN_PASSWORD` | Son mot de passe (règle : 6 caractères, une majuscule, une minuscule, un chiffre) |

Le SuperAdmin n'est créé qu'une fois, au premier démarrage sur une base vide ; changer ensuite
`SUPERADMIN_PASSWORD` n'a plus d'effet sur ce compte. Ne pas retirer ces deux secrets : ils servent à
initialiser toute nouvelle installation.

### 2.4 Adresse du serveur écrite en dur

L'adresse du serveur actuel, `16.192.3.43`, est écrite à six endroits. **À remplacer par votre adresse (ou votre
domaine) avant le premier déploiement**, sinon le front appellera l'ancien serveur :

| Fichier | Ce qu'elle y fait |
|---|---|
| `docker-compose.yml` | `NEXT_PUBLIC_API_BASE_URL` (adresse de l'API **figée dans le build du front**) et chemin du certificat (commenté) |
| `nginx/conf.d/default.conf` | `server_name` des blocs HTTP et HTTPS |
| `.github/workflows/deployment_prod.yml` | `ALLOWED_ORIGINS` écrit dans le `.env` à chaque déploiement |
| `fastApiProject/app/services/user_service.py` | Valeur par défaut des liens d'activation si `FRONTEND_BASE_URL` est absent |
| `fastApiProject/scripts/prod-safety-check.sh` | Contrôle de l'adresse de l'API dans `docker-compose.yml` |
| `fastApiProject/scripts/generate_signup_link.py` | Valeur par défaut de l'adresse du front |

Renseigner aussi `FRONTEND_BASE_URL` dans `fastApiProject/.env` du serveur (absent aujourd'hui).

### 2.5 Premier démarrage sur une base vide

Au démarrage, l'API crée les collections et y charge les données de `fastApiProject/app/connector/` :

- `models_config.json` : 6 modèles d'IA, dont 4 actifs (`gpt-4o-mini`, `mistral-small`, `dall-e-3`,
  `amazon-nova-reel-1-0`) et 2 désactivés (`stable-diffusion-3`, `runway-gen-2` : adresses EdenAI à valider) ;
- `doc_link.json` : les 19 liens de la page Documentation ;
- `organismes_seed.json` : **un organisme « test » (code `TEST`)**, à supprimer ou à renommer une fois vos
  propres organismes créés ;
- le compte SuperAdmin des secrets ci-dessus.

Ensuite : créer les organismes, les administrateurs, les groupes et les sessions depuis l'interface
(GETTING-STARTED.md, section « Première connexion »).

## 3. Accès de l'installation actuelle fermés à la remise

À faire par le propriétaire actuel, une fois le dépôt transmis. La nouvelle équipe n'a rien à faire ici, mais
peut vérifier que c'est fait.

- [ ] Dépôt : transférer la propriété ou donner l'accès à la nouvelle équipe ; retirer les accès qui ne servent
      plus ; supprimer la branche distante `prod-archive-2026-10-12`.
- [ ] Secrets GitHub Actions de l'ancienne installation : supprimés ou remplacés par ceux de la nouvelle (2.3).
- [ ] Serveur EC2 actuel (`16.192.3.43`) : arrêté puis supprimé, avec son volume et sa paire de clés SSH ; aucune
      donnée n'est reprise.
- [ ] Clé API EdenAI de l'ancienne installation : révoquée.
- [ ] Accès AWS de l'ancienne installation (clés IAM, SES si utilisé) : révoqués.
- [ ] Clés d'API de 2024 présentes dans l'historique git (commit `93885d9`, ancien `.env.example` : OpenAI,
      Replicate, Google, Mistral, Mailgun) : confirmer leur révocation dans chaque console. Le dépôt est privé et
      ces clés ne servent plus ; l'historique n'a volontairement pas été réécrit.

## 4. État fonctionnel

### 4.1 Ce qui marche

Rôles SuperAdmin, Admin, Formateur et Formé avec cloisonnement par organisme ; organismes, administrateurs,
groupes, import CSV ; sessions et templates de session avec allocation de modèles ; conversation (texte, comparaison
de modèles), génération d'images et de vidéos ; consommation et budgets ; commentaires ; documentation ; facturation
**côté API** (voir 4.2) ; journal d'audit des actions sensibles.

### 4.2 Mis de côté (décidé, à reprendre plus tard)

| Sujet | État | Pour reprendre |
|---|---|---|
| Écran de facturation | L'API est complète (brouillons, émission, avoirs, « payée », PDF, facturation mensuelle de la consommation) ; aucun écran, tout passe par Swagger | Commencer par les champs légaux de l'organisme dans le formulaire (indispensables à l'émission), puis l'écran SuperAdmin, puis la lecture pour l'Admin |
| Commentaires : suppression par l'Admin, statut « traité » | Seul le SuperAdmin supprime ; pas de statut | Utile quand de vrais commentaires arriveront. Question ouverte : qui peut marquer « traité » |
| Audit des générations et de l'écriture d'un commentaire | Non audités : les générations sont déjà dans le registre de consommation | À revoir si un besoin de traçabilité apparaît |
| Audit des modifications | La trace liste tous les champs envoyés par le formulaire, même inchangés | Relire la fiche avant la modification et ne tracer que les différences |

### 4.3 Bloqué

| Sujet | Bloqué par |
|---|---|
| HTTPS | Un nom de domaine (procédure : DOMAIN-SSL-SETUP.md ; passer `HTTPS_ENABLED=true` dans le workflow ce jour-là) |
| Envoi de mails | Un domaine vérifié pour l'expéditeur ; en attendant, les liens d'activation et de réinitialisation s'affichent dans l'interface |
| Mot de passe oublié en libre-service | Le mail ; aujourd'hui seuls un Admin ou un Formateur envoient un lien de réinitialisation |

### 4.4 Abandonné

- Suppression de ses images et vidéos par l'utilisateur : décidé de tout conserver.

## 5. Décisions déjà prises

Elles ont été discutées et tranchées ; les rouvrir demande une raison nouvelle.

**Code et conventions**
- Noms de fonctions en français (règles dans le README) ; **URL des routes de l'API en anglais** (contrat entre le
  front, l'API et nginx) ; composants React, noms de fichiers du front et propriétés des contextes en anglais.
- Interface, messages et journaux en français, avec vouvoiement ; « Formé » pour le rôle d'apprenant.
- Messages à l'utilisateur par `alert()` et confirmations par `confirm()` natifs : une bibliothèque de notifications
  a été essayée puis retirée (jugée moins claire).
- Python : boucles `for` explicites, imports en tête de fichier ; commits d'une ligne en français.

**Rôles**
- Le SuperAdmin n'a pas d'organisme ; il a les mêmes possibilités que l'Admin (sessions, groupes, templates) et
  choisit l'organisme dans une liste quand il crée quelque chose. Il lit et supprime les commentaires mais n'en écrit
  pas.
- Les droits d'un Admin viennent de l'organisme inscrit sur son compte ; la liste des administrateurs d'un
  organisme (et son « principal ») est tenue en accord automatiquement ; le principal n'est qu'une étiquette.
- Personne ne peut se désactiver ni changer son propre rôle.

**Facturation**
- De vraies factures (mentions légales), en centimes entiers ; PDF généré une seule fois à l'émission puis archivé.
- Toujours un brouillon avant émission, jamais d'émission automatique ; seul le SuperAdmin émet, l'Admin est
  destinataire.
- Consommation : registre à part (une ligne par appel EdenAI, en micro-dollars), facturation postpayée de la
  consommation réelle, une ligne par modèle, TVA 20 %.

**Sécurité et exploitation**
- Connexion : 60 tentatives par minute et par adresse IP, plus un verrou par compte (5 échecs, puis 30 s doublées
  à chaque échec, 15 min au plus).
- Politique de sécurité du contenu (CSP) bloquante dans nginx ; en-têtes de sécurité en place.
- Journaux de l'API conservés 6 mois. Le journal d'audit enregistre le nom et l'organisme des éléments supprimés,
  et seulement les valeurs courtes (dates, statut, durée) des modifications, jamais les textes libres.
- Historique git conservé tel quel (pas de réécriture), après un scan gitleaks.
- Déploiement : `git push origin dev:prod` une fois la CI de `dev` verte.

## 6. Dette et points ouverts

En plus des limites du README :

- Pas de test automatisé du front (`tsc`, `eslint`, build et parcours manuel seulement).
- `react-query` en version 3 : migration vers `@tanstack/react-query` non faite (`npm audit` signale encore des
  alertes indirectes, via des dépendances de dépendances).
- Gros composants du front (`users-management`, `templates-management`, `model-allocation`) et quelques fonctions
  longues du back (`creer_session`, `resoudre_droits_modeles`, `cloner_template_dans_session`,
  `confirmer_import`) à découper.
- Les sauvegardes MongoDB restent sur le serveur, sans alerte en cas d'échec.
- La route `/users/register` (SuperAdmin) n'ajoute pas un Admin créé par elle à la liste des administrateurs de son
  organisme (le front ne l'utilise que pour créer des SuperAdmin).
- Le contenu de la page Documentation est à revoir (technologies réellement utilisées).
