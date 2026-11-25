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
| Chaque semaine | Disque, logs de l'API, une sauvegarde de la base |
| Chaque mois | Copier une sauvegarde hors du serveur, dépendances (la CI signale les erreurs) |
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

# Fichier de logs de l'API (traces d'audit comprises) : il survit aux déploiements
docker exec api tail -n 50 /fastApiProject/logs/app.log

# MongoDB et nginx
docker logs mongodb --since 24h 2>&1 | grep -iE "error|failed" | tail -10
docker logs nginx --since 24h 2>&1 | grep -iE "error|502|503" | tail -10
```

Les logs Docker sont limités à 3 fichiers de 10 Mo par conteneur ; `app.log` tourne sur 5 fichiers de 10 Mo.

---

## Sauvegarde et restauration

Aucune commande ci-dessous ne contient le mot de passe de la base : elles lisent les variables du conteneur.
N'écrivez jamais un mot de passe dans une commande copiée dans un guide ou dans le dépôt.

### Sauvegarde sans interruption (`mongodump`)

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

Le disque du serveur est limité : copiez régulièrement une sauvegarde sur votre poste
(`scp ubuntu@<adresse du serveur>:~/sauvegardes/<fichier> .`) puis supprimez les plus anciennes sur le serveur.

### Restauration (opération destructive)

Faites d'abord une sauvegarde de l'état actuel, puis :

```bash
docker exec -i mongodb sh -c 'mongorestore --username "$MONGO_INITDB_ROOT_USERNAME" --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --archive --gzip --drop' < ~/sauvegardes/<fichier>.archive.gz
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

Si la compromission est probable : changer `SECRET_KEY`, le mot de passe SuperAdmin, la clé EdenAI et les clés AWS
(secrets GitHub et `.env` du serveur), puis redéployer. Le changement des identifiants MongoDB demande une procédure
dédiée : à valider avant de l'utiliser.

---

## À valider (retiré de l'ancien guide)

- Sauvegardes planifiées (cron) : aucune n'est décrite dans le dépôt ; à mettre en place si besoin.
- Pare-feu : seuls les ports 22, 80 et 443 doivent être ouverts dans le groupe de sécurité AWS (MongoDB, Redis, l'API
  et Uptime Kuma sont liés à 127.0.0.1). Vérification à faire depuis la console AWS.
- Certificat HTTPS : voir [DOMAIN-SSL-SETUP.md](DOMAIN-SSL-SETUP.md).

---

**Dernière mise à jour** : 3 novembre 2026
