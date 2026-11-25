#!/bin/bash
# Sauvegarde quotidienne de MongoDB (production).
#
# Ce script est la copie de référence versionnée. Le serveur exécute sa propre copie,
# ~/backups/mongo-backup.sh (le cron ne lit pas le dépôt) : après toute modification ici,
# recopier le fichier sur le serveur et garder les deux identiques.
#
# Cron du serveur (utilisateur ubuntu), tous les jours à 2 h (UTC) :
#   0 2 * * * /home/ubuntu/backups/mongo-backup.sh
#
# Ce que fait le script :
#   - exécute mongodump dans le conteneur « mongodb » (toutes les bases, archive compressée) ;
#   - les identifiants sont lus dans les variables du conteneur : aucun mot de passe n'est écrit ici ;
#   - réessaie jusqu'à 6 fois (20 secondes d'écart) ; l'archive n'est gardée que si elle n'est pas vide
#     et si « gzip -t » la valide ;
#   - supprime les archives de plus de 14 jours ;
#   - écrit son résultat dans le journal système (étiquette « mongodb-backup »).
#
# Archives : ~/backups/mongo-daily-hote/mongo_AAAAMMJJ_HHMMSS.archive.gz
# Vérifier : journalctl -t mongodb-backup --since "2 days ago"
# Restaurer : voir md_ressources/MAINTENANCE-PROCEDURES.md (section « Restauration »).
set -u
DEST="$HOME/backups/mongo-daily-hote"
mkdir -p "$DEST"
FICHIER="$DEST/mongo_$(date +%Y%m%d_%H%M%S).archive.gz"
for tentative in 1 2 3 4 5 6; do
  docker exec mongodb sh -c 'mongodump --username "$MONGO_INITDB_ROOT_USERNAME" --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --archive --gzip --quiet' > "$FICHIER" 2>/dev/null
  if [ -s "$FICHIER" ] && gzip -t "$FICHIER" 2>/dev/null; then
    echo "Sauvegarde MongoDB OK : $FICHIER ($(du -h "$FICHIER" | cut -f1))" | logger -t mongodb-backup
    find "$DEST" -name 'mongo_*.archive.gz' -mtime +14 -delete
    exit 0
  fi
  rm -f "$FICHIER"; sleep 20
done
echo "Sauvegarde MongoDB ECHEC après 6 tentatives" | logger -t mongodb-backup
exit 1
