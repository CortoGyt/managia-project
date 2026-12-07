#!/usr/bin/env bash
# Rapatrie sur le poste de travail la dernière sauvegarde MongoDB du serveur de production.
#
# Pourquoi : les archives quotidiennes (mongo-backup.sh, cron du serveur) restent sur le disque du serveur,
# le même que la base. Ce script en garde une copie hors du serveur.
#
# Où : archives dans $MANAGIA_SAUVEGARDES (par défaut ~/managia-sauvegardes), JAMAIS dans le dépôt :
# elles contiennent toute la base, empreintes de mots de passe comprises.
#
# Connexion : alias SSH $MANAGIA_SSH_HOTE (par défaut « managia-prod »), défini dans ~/.ssh/config du poste.
# Aucun chemin de clé ni identifiant dans ce script.
#
# Usage :
#   rapatrier-sauvegarde.sh                       rapatrie la dernière archive du serveur
#   rapatrier-sauvegarde.sh --une-fois-par-jour   ne fait rien si une archive a déjà été rapatriée aujourd'hui
#
# Vérification : chaque archive est testée par gzip -t avant d'être gardée. Conservation : 30 jours.
# Journal : $MANAGIA_SAUVEGARDES/rapatriement.log
# Restauration : voir md_ressources/MAINTENANCE-PROCEDURES.md (même format que les archives du serveur).

set -euo pipefail

HOTE="${MANAGIA_SSH_HOTE:-managia-prod}"
DEST="${MANAGIA_SAUVEGARDES:-$HOME/managia-sauvegardes}"
DOSSIER_DISTANT="backups/mongo-daily-hote"
CONSERVATION_JOURS=30
JOURNAL="$DEST/rapatriement.log"
TEMOIN="$DEST/.derniere-reussite"

mkdir -p "$DEST"
chmod 700 "$DEST"

journaliser() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') $1" >> "$JOURNAL"
}

echouer() {
    journaliser "ECHEC : $1"
    echo "Rapatriement de la sauvegarde : ECHEC ($1). Détail : $JOURNAL" >&2
    exit 1
}

aujourdhui="$(date '+%Y-%m-%d')"
if [[ "${1:-}" == "--une-fois-par-jour" && -f "$TEMOIN" && "$(cat "$TEMOIN")" == "$aujourdhui" ]]; then
    exit 0
fi

# Nom de la dernière archive du serveur (format mongo_AAAAMMJJ_HHMMSS.archive.gz)
derniere="$(ssh -o BatchMode=yes -o ConnectTimeout=10 "$HOTE" \
    "ls -1t ~/$DOSSIER_DISTANT/mongo_*.archive.gz 2>/dev/null | head -1")" \
    || echouer "serveur injoignable par l'alias SSH « $HOTE »"
[[ -n "$derniere" ]] || echouer "aucune archive trouvée dans ~/$DOSSIER_DISTANT sur le serveur"

nom="$(basename "$derniere")"
cible="$DEST/$nom"

if [[ -f "$cible" ]]; then
    journaliser "OK : $nom déjà présente, rien à copier"
else
    temporaire="$cible.partiel"
    scp -q -o BatchMode=yes -o ConnectTimeout=10 "$HOTE:$derniere" "$temporaire" \
        || { rm -f "$temporaire"; echouer "copie de $nom impossible"; }
    gzip -t "$temporaire" 2>/dev/null \
        || { rm -f "$temporaire"; echouer "$nom corrompue (gzip -t)"; }
    chmod 600 "$temporaire"
    mv "$temporaire" "$cible"
    journaliser "OK : $nom rapatriée ($(du -h "$cible" | cut -f1))"
fi

# Conservation : supprime les archives de plus de 30 jours
find "$DEST" -maxdepth 1 -name 'mongo_*.archive.gz' -mtime +"$CONSERVATION_JOURS" -delete

echo "$aujourdhui" > "$TEMOIN"
