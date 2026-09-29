#!/usr/bin/env python3
"""
Initialise les indexes MongoDB et les structures de données pour la génération des matricules.

Ce script assure :
1. Index unique sur organismes_db.org_code (pour garantir un code par organisation)
2. counters_db existe et est prêt pour les incréments atomiques

Exécutez ceci après les modifications du schéma et avant le déploiement en production.
Utilisation : python3 scripts/init_matricule_infrastructure.py
"""

import sys
from pathlib import Path

# Ajoute le répertoire parent au chemin pour les imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger
from pymongo import ASCENDING
from pymongo.errors import OperationFailure, PyMongoError

logger = get_logger(__name__)


def create_indexes():
    """Crée les indexes requis pour l'infrastructure des matricules."""
    mongo = MongoAccess()

    logger.info("Initialisation des indexes de l'infrastructure des matricules")

    # Index 1: index unique sur org_code
    try:
        organismes_col = mongo.db["organismes_db"]
        result = organismes_col.create_index(
            [("org_code", ASCENDING)],
            unique=True,
            name="unique_org_code"
        )
        logger.info(f"Création de l'index unique sur organismes_db.org_code: {result}")
    except OperationFailure as e:
        if "already exists" in str(e):
            logger.info("L'index existe déjà sur organismes_db.org_code")
        else:
            logger.error(f"Erreur lors de la création de l'index sur organismes_db.org_code: {e}")
            raise
    except PyMongoError as e:
        logger.error(f"Erreur lors de la création de l'index sur organismes_db.org_code: {e}")
        raise

    # Index 2: Index sur counters_db pour un accès rapide
    try:
        counters_col = mongo.db["counters_db"]
        result = counters_col.create_index(
            [("org_code", ASCENDING), ("initials", ASCENDING)],
            name="org_code_initials_idx"
        )
        logger.info(f"Création de l'index sur counters_db (org_code, initials): {result}")
    except OperationFailure as e:
        if "already exists" in str(e):
            logger.info("L'index existe déjà sur counters_db")
        else:
            logger.error(f"Erreur lors de la création de l'index sur counters_db: {e}")
            raise
    except PyMongoError as e:
        logger.error(f"Erreur lors de la création de l'index sur counters_db: {e}")
        raise

    logger.info("Initialisation de l'infrastructure des matricules terminée")


if __name__ == "__main__":
    try:
        create_indexes()
    except Exception as e:  # noqa: BLE001
        logger.error(f"FATAL : L'initialisation a échoué : {e}")
        sys.exit(1)
