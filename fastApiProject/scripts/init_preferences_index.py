#!/usr/bin/env python3
"""
script de migration pour créer un index MongoDB sur la collection preferences.
À exécuter une seule fois : python scripts/init_preferences_index.py
"""

import os
import sys

from pymongo import ASCENDING

# Ajoute le répertoire racine du projet au chemin
ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger

logger = get_logger(__name__)


def main():
    try:
        db = MongoAccess()
        preferences_col = db.preference_collection

        # Crée un index unique sur organism_id
        result = preferences_col.create_index([("organism_id", ASCENDING)], unique=True)
        logger.info(f"Index créé avec succès : {result}")

        # Vérifie que l'index existe
        indexes = preferences_col.list_indexes()
        for index in indexes:
            if "organism_id" in index.get("key", {}):
                logger.info(f"Index vérifié : {index}")

        logger.info("Migration terminée !")
        return 0
    except Exception as e:  # noqa: BLE001
        logger.error(f"Erreur lors de la création de l'index sur preferences : {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
