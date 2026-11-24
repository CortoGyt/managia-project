"""
Utilitaires pour la gestion atomique des compteurs et la génération de matricules.
Gère les compteurs scoped (portée) par paire (org_code, initials).
"""

import unicodedata
from datetime import datetime, timezone

from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


def normaliser_initiales(prenom: str, nom: str) -> str:
    """
    Extrait et normalise les initiales à partir du prénom et du nom.

    Supprime les accents/diacritiques et renvoie les initiales en majuscules.

    Args:
        prenom: Prénom (peut contenir des accents, par ex., "Thierry", "José")
        nom: Nom de famille (peut contenir des accents, par ex., "Margoulin", "García")

    Returns:
        str: Initiales en majuscules sur deux caractères (par ex., "TM", "JG")

    Exemple:
        normaliser_initiales("Thierry", "Margoulin") -> "TM"
        normaliser_initiales("José", "García") -> "JG"
    """
    def retirer_accents(text: str) -> str:
        """Supprime les accents et les diacritiques du texte."""
        nfkd = unicodedata.normalize('NFKD', text)
        ascii_text = nfkd.encode('ascii', 'ignore').decode('utf-8')
        return ascii_text.strip()

    prenom_clean = retirer_accents(prenom)
    nom_clean = retirer_accents(nom)

    # S'assurer que nous avons au moins un caractère de chaque
    prenom_initial = prenom_clean[0].upper() if prenom_clean else "X"
    nom_initial = nom_clean[0].upper() if nom_clean else "X"

    return f"{prenom_initial}{nom_initial}"


def obtenir_sequence_matricule_suivante(org_code: str, initials: str) -> int:
    """
    Incrémente de manière atomique et renvoie le prochain numéro de séquence de matricule.

    Utilise find_one_and_update atomique de MongoDB pour garantir un incrément sûr pour les threads
    pour une paire donnée (org_code, initials). Crée le document du compteur lors du premier appel.

    Args:
        org_code: Code de l'organisation (par ex., "ISEN", "ESTACA", "SYSADMIN")
        initials: Initiales en majuscules sur deux caractères (par ex., "TM", "LG")

    Returns:
        int: Prochain numéro de séquence (1 pour le premier utilisateur, 2 pour le deuxième, etc.)

    Raises:
        PyMongoError : Si l'opération MongoDB échoue (journalisée puis relancée)

    Exemple:
        seq1 = obtenir_sequence_matricule_suivante("ISEN", "TM")  # Renvoie 1
        seq2 = obtenir_sequence_matricule_suivante("ISEN", "TM")  # Renvoie 2
        seq3 = obtenir_sequence_matricule_suivante("ISEN", "LG")  # Renvoie 1 (initiales différentes)
    """
    mongo = MongoAccess()
    counters_col = mongo.db["counters_db"]

    counter_id = f"{org_code}_{initials}"

    try:
        result = counters_col.find_one_and_update(
            filter={"_id": counter_id},
            update={
                "$inc": {"seq": 1},
                "$set": {
                    "org_code": org_code,
                    "initials": initials,
                    "last_updated": datetime.now(timezone.utc)
                }
            },
            upsert=True,
            return_document=True  # Renvois un document mis à jour
        )

        sequence = result.get("seq", 1)
        logger.debug(f"Compteur incrémenté: {counter_id} -> seq={sequence}")
        return sequence

    except PyMongoError:
        logger.exception(f"Erreur lors de l'incrémentation du compteur pour {counter_id}")
        raise


def generer_matricule(organisme_code: str, prenom: str, nom: str) -> str:
    """
    Génère un matricule unique au format : ORG_CODE-INITIALS-###

    Processus :
    1. Normaliser prenom/nom pour extraire des initiales propres (accents supprimés)
    2. Incrémenter de manière atomique le compteur pour (org_code, initials)
    3. Format : f"{org_code}-{initials}-{seq:03d}"

    Args:
        organisme_code: Code de l'organisation (par ex., "ISEN", "ESTACA", "SYSADMIN")
        prenom: Prénom (peut contenir des accents)
        nom: Nom de famille (peut contenir des accents)

    Returns:
        str: Matricule généré (par ex., "ISEN-TM-001", "ESTACA-LG-042")

    Exemple:
        generer_matricule("ISEN", "Thierry", "Margoulin") -> "ISEN-TM-001"
        generer_matricule("ISEN", "Thierry", "Margoulin") -> "ISEN-TM-002"  # Suivant TM
        generer_matricule("ESTACA", "Laurent", "Gaubil") -> "ESTACA-LG-001"
    """
    # Etape 1: Extraire et normaliser les initiales
    initials = normaliser_initiales(prenom, nom)
    logger.debug(f"Extracted initials: {prenom} {nom} -> {initials}")

    # Etape 2: Obtenir le prochain numéro de séquence (incrémentation atomique)
    seq = obtenir_sequence_matricule_suivante(organisme_code, initials)

    # Etape 3: Formater le matricule
    matricule = f"{organisme_code}-{initials}-{seq:03d}"
    logger.info(f"Generated matricule: {matricule} (org={organisme_code}, initials={initials}, seq={seq})")

    return matricule
