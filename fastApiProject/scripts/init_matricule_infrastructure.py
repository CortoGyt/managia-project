#!/usr/bin/env python3
"""
Initialize MongoDB indexes and data structures for matricule generation.

This script ensures:
1. Unique index on organismes_db.org_code (to guarantee one code per org)
2. counters_db exists and is ready for atomic increments

Run this after schema changes and before deploying to production.
Usage: python3 scripts/init_matricule_infrastructure.py
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger
from pymongo import ASCENDING
from pymongo.errors import OperationFailure, PyMongoError

logger = get_logger(__name__)


def create_indexes():
    """Create required indexes for matricule infrastructure."""
    mongo = MongoAccess()

    logger.info("Initializing matricule infrastructure indexes")

    # Index 1: Unique index on org_code
    try:
        organismes_col = mongo.db["organismes_db"]
        result = organismes_col.create_index(
            [("org_code", ASCENDING)],
            unique=True,
            name="unique_org_code"
        )
        logger.info(f"Created unique index on organismes_db.org_code: {result}")
    except OperationFailure as e:
        if "already exists" in str(e):
            logger.info("Index already exists on organismes_db.org_code")
        else:
            logger.error(f"Error creating index on organismes_db.org_code: {e}")
            raise
    except PyMongoError as e:
        logger.error(f"Error creating index on organismes_db.org_code: {e}")
        raise

    # Index 2: Index on counters_db for fast lookup
    try:
        counters_col = mongo.db["counters_db"]
        result = counters_col.create_index(
            [("org_code", ASCENDING), ("initials", ASCENDING)],
            name="org_code_initials_idx"
        )
        logger.info(f"Created index on counters_db (org_code, initials): {result}")
    except OperationFailure as e:
        if "already exists" in str(e):
            logger.info("Index already exists on counters_db")
        else:
            logger.error(f"Error creating index on counters_db: {e}")
            raise
    except PyMongoError as e:
        logger.error(f"Error creating index on counters_db: {e}")
        raise

    logger.info("Matricule infrastructure initialization complete")


if __name__ == "__main__":
    try:
        create_indexes()
    except Exception as e:  # noqa: BLE001
        logger.error(f"FATAL: Initialization failed: {e}")
        sys.exit(1)
