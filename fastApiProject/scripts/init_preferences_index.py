#!/usr/bin/env python3
"""
Migration script to create MongoDB index on preferences collection.
Run once: python scripts/init_preferences_index.py
"""

import os
import sys

from pymongo import ASCENDING

# Add project root to path
ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger

logger = get_logger(__name__)


def main():
    try:
        db = MongoAccess()
        preferences_col = db.preference_collection

        # Create unique index on organism_id
        result = preferences_col.create_index([("organism_id", ASCENDING)], unique=True)
        logger.info(f"Index created successfully: {result}")

        # Verify index exists
        indexes = preferences_col.list_indexes()
        for index in indexes:
            if "organism_id" in index.get("key", {}):
                logger.info(f"Verified index: {index}")

        logger.info("Migration complete!")
        return 0
    except Exception as e:  # noqa: BLE001
        logger.error(f"Error creating index: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
