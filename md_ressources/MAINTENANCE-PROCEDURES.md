# Procédures de maintenance en production

Ce guide décrit l'exploitation courante du serveur de production (EC2, projet dans `~/managia-project`).
Sauf mention contraire, les commandes se lancent en SSH sur le serveur, depuis `~/managia-project`.

Services : `nginx`, `api`, `react`, `mongodb`, `redis`, `uptime-kuma`, et `mongo-init` (tâche d'initialisation de
la réplication : il s'arrête une fois terminé, `Exited (0)` est donc normal).

---

## Rythme conseillé

| Fréquence | À faire |
|-----------|---------|
| Chaque jour | Conteneurs, santé de l'API |
| Chaque semaine | Disque, logs de l'API, présence des sauvegardes quotidiennes |
| Chaque mois | Vérifier le rapatriement des sauvegardes (`~/managia-sauvegardes/rapatriement.log` du poste), dépendances (la CI signale les erreurs) |
| Chaque trimestre | Revoir les secrets et les ports ouverts (groupe de sécurité AWS) |

---

## Vérifications courantes

### Conteneurs

```bash
docker ps --format "table {{.Names}}\t{{.Status}}"
```

Attendu : `api`, `react`, `nginx` en `Up` ; `mongodb`, `redis` et `uptime-kuma` en `Up (healthy)`.
Alerte si un conteneur est `Restarting` (boucle de plantage), `Exited` (hors `mongo-init`) ou absent.

Tous les services ont `restart: unless-stopped` et Docker démarre avec le serveur : après un redémarrage de
l'instance ou un plantage, le site repart seul.

### Santé de l'API

```bash
curl -s http://localhost:8002/health      # directement sur l'API (port lié à 127.0.0.1)
curl -s http://localhost/api/health       # par nginx, comme le font les visiteurs
```

Réponse attendue : `{"status":"healthy","services":{"mongodb":"connected"}}`. Si MongoDB ne répond pas,
l'API renvoie le code 503 avec `{"status":"unhealthy"}`.

Uptime Kuma n'est pas public (port 8080 lié à 127.0.0.1). Depuis votre poste :
`ssh -L 8080:localhost:8080 ubuntu@<adresse du serveur>`, puis ouvrir `http://localhost:8080`.

### Disque

```bash
df -h /                          # le déploiement exige au moins 5 Go libres
docker system df                 # ce que Docker occupe
sudo du -sh /data/mongo          # la base de données
```

Pour libérer de l'espace sans toucher aux données :

```bash
docker builder prune -f          # cache de construction des images (la cause habituelle)
docker image prune -f            # images inutilisées
```

Chaque déploiement reconstruit les images et laisse environ 3,4 Go de cache de construction. Lancez donc
`docker builder prune -f` **avant** le déploiement (pour disposer des 5 Go libres exigés) **et après** (pour
rendre l'espace) : sans ce nettoyage, l'espace libre peut passer sous les 5 Go dès le déploiement suivant.

Ne lancez jamais `docker compose down -v` ni `docker system prune --volumes` : ils suppriment les volumes
nommés (logs de l'API, configuration d'Uptime Kuma, données Redis).

### Logs

```bash
# Erreurs récentes de l'API
docker logs api --since 24h 2>&1 | grep -iE "error|erreur|exception" | tail -20

# Fichiers de logs de l'API (traces d'audit comprises) : ils survivent aux déploiements
docker exec api ls -la /fastApiProject/logs/
docker exec api tail -n 50 /fastApiProject/logs/app.log

# MongoDB et nginx
docker logs mongodb --since 24h 2>&1 | grep -iE "error|failed" | tail -10
docker logs nginx --since 24h 2>&1 | grep -iE "error|502|503" | tail -10
```

Les logs Docker sont limités à 3 fichiers de 10 Mo par conteneur. `app.log` tourne chaque jour à minuit (UTC) :
les fichiers `app.log.AAAA-MM-JJ` sont conservés 183 jours (six mois), puis supprimés. Cette durée vaut aussi pour
les traces d'audit, qui contiennent des adresses e-mail.

---

## Sauvegarde et restauration

Aucune commande ci-dessous ne contient le mot de passe de la base : elles lisent les variables du conteneur.
N'écrivez jamais un mot de passe dans une commande copiée dans un guide ou dans le dépôt.

### Sauvegarde quotidienne automatique

Une tâche `cron` lance tous les jours à 2 h (UTC) le script `~/backups/mongo-backup.sh` (`crontab -l` pour la voir).
Une copie de référence est versionnée dans `fastApiProject/scripts/mongo-backup.sh` (même logique, avec des
commentaires) ; le cron lance la copie du serveur, `~/backups/mongo-backup.sh`, qu'il faut garder identique.

- Les archives vont dans `~/backups/mongo-daily-hote/`, sous la forme `mongo_AAAAMMJJ_HHMMSS.archive.gz`.
- Le script réessaie jusqu'à 6 fois (20 secondes d'écart) et ne garde l'archive que si elle n'est pas vide et si
  `gzip -t` la valide.
- Il supprime les archives de plus de 14 jours.
- Il écrit son résultat dans le journal système, sous l'étiquette `mongodb-backup`.

Pour vérifier :

```bash
ls -lh ~/backups/mongo-daily-hote/ | tail -5
journalctl -t mongodb-backup --since "2 days ago"
```

Le script écrit aussi son résultat dans MongoDB. Le SuperAdmin est prévenu dans l'application : une cloche dans la barre du haut signale l'absence de sauvegarde réussie depuis plus de 26 heures (en production seulement), et la page `/sauvegardes` montre l'état et l'historique. Le détail d'un échec
(« Sauvegarde MongoDB ECHEC ») se lit dans ce journal. Les archives restent sur le disque du serveur ; une copie
quotidienne est rapatriée sur le poste de travail (voir plus bas).
Une archive se restaure avec la commande de restauration ci-dessous.

### Sauvegarde manuelle sans interruption (`mongodump`)

```bash
mkdir -p ~/sauvegardes
docker exec mongodb sh -c 'mongodump --username "$MONGO_INITDB_ROOT_USERNAME" --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --db "$MONGO_INITDB_DATABASE" --archive --gzip' > ~/sauvegardes/mongo-$(date +%F).archive.gz
ls -lh ~/sauvegardes/
```

À valider une fois : `docker exec mongodb which mongodump` doit afficher un chemin. Sinon, utilisez la copie à froid.

### Copie complète à froid (arrêt de MongoDB quelques dizaines de secondes)

```bash
docker compose stop mongodb
sudo tar -czf ~/mongo-sauvegarde-$(date +%F).tgz -C /data mongo
docker compose start mongodb
curl -s http://localhost:8002/health
```

**Copie hors du serveur.** `fastApiProject/scripts/rapatrier-sauvegarde.sh`, lancé sur le poste de travail (WSL),
rapatrie la dernière archive du serveur dans `~/managia-sauvegardes/` (hors du dépôt : les archives contiennent toute
la base), la vérifie par `gzip -t` et garde 30 jours. Il passe par l'alias SSH `managia-prod` de `~/.ssh/config`
(clé copiée dans `~/.ssh/`, droits 600). Il se lance une fois par jour à l'ouverture du premier terminal (deux lignes
dans `~/.bashrc`, avec un avertissement si rien n'a été rapatrié depuis plus de deux jours) ; on peut aussi le lancer
à la main. Journal : `~/managia-sauvegardes/rapatriement.log`.

### Restauration (opération destructive)

Faites d'abord une sauvegarde de l'état actuel, puis :

```bash
docker exec -i mongodb sh -c 'mongorestore --username "$MONGO_INITDB_ROOT_USERNAME" --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --archive --gzip --drop' < ~/backups/mongo-daily-hote/<fichier>.archive.gz
curl -s http://localhost:8002/health
```

`--drop` supprime chaque collection avant de la restaurer. Pour une copie à froid : `docker compose stop mongodb`,
mettre l'ancien dossier `/data/mongo` de côté (`sudo mv`), extraire l'archive dans `/data`, puis
`docker compose start mongodb`.

---

## Reprise après incident

| Situation | Action |
|-----------|--------|
| Un conteneur est arrêté ou absent | `docker compose up -d` recrée ceux qui manquent |
| Un seul service à relancer | `docker compose restart <service>` (un `restart` ne relit pas `.env` : après une modification de `.env`, utilisez `docker compose up -d <service>`) |
| L'API répond 503 | `docker logs mongodb --tail 50`, puis voir ci-dessous |
| MongoDB plante au démarrage (code 139) | Contournement `GLIBC_TUNABLES` expliqué en commentaire dans `docker-compose.yml` |
| Disque plein | Section « Disque » ci-dessus, puis relancer le déploiement |
| Le déploiement est refusé (moins de 5 Go) | `docker builder prune -f`, puis relancer le travail en échec dans GitHub Actions |

### Soupçon de compromission

```bash
# 1. Conserver les preuves avant toute action
mkdir -p ~/incident
for s in api mongodb nginx; do docker logs $s > ~/incident/$s-$(date +%Y%m%d-%H%M%S).log 2>&1; done

# 2. Connexions SSH suspectes
sudo grep -E "sshd|Failed" /var/log/auth.log | tail -50
```

Si la compromission est probable : changer `SECRET_KEY`, la clé EdenAI et les clés AWS (secrets GitHub et `.env`
du serveur), puis redéployer. Le mot de passe SuperAdmin se change **dans l'application**, par une réinitialisation
(route `send-password-reset` ; sans envoi de mail, le lien est écrit dans `logs/mail_dry_run` de l'API) : modifier le
secret `SUPERADMIN_PASSWORD` ne change pas un compte qui existe déjà, il ne sert qu'à le créer. En production,
`SUPERADMIN_EMAIL` doit rester l'adresse du SuperAdmin existant, sinon le démarrage en crée un second. Le changement
des identifiants MongoDB demande une procédure dédiée : à valider avant de l'utiliser.

---

## À valider

- Sauvegardes : la copie du dépôt et celle du serveur sont à garder identiques (le cron lance celle du serveur).
- Pare-feu : seuls les ports 22, 80 et 443 doivent être ouverts dans le groupe de sécurité AWS (MongoDB, Redis, l'API
  et Uptime Kuma sont liés à 127.0.0.1). Vérification à faire depuis la console AWS.
- Certificat HTTPS : voir [DOMAIN-SSL-SETUP.md](DOMAIN-SSL-SETUP.md).

---
