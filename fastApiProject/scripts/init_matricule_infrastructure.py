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

    print("\n" + "="*70)
    print("Initializing matricule infrastructure indexes")
    print("="*70)

    # Index 1: Unique index on org_code
    try:
        organismes_col = mongo.db["organismes_db"]
        result = organismes_col.create_index(
            [("org_code", ASCENDING)],
            unique=True,
            name="unique_org_code"
        )
        print(f"✅ Created unique index on organismes_db.org_code: {result}")
        logger.info("Created unique index on organismes_db.org_code")
    except OperationFailure as e:
        if "already exists" in str(e):
            print("⚠️  Index already exists on organismes_db.org_code")
            logger.info("Index already exists on organismes_db.org_code")
        else:
            print(f"❌ Error creating index on organismes_db.org_code: {e}")
            logger.error(f"Error creating index on organismes_db.org_code: {e}")
            raise
    except PyMongoError as e:
        print(f"❌ Error creating index on organismes_db.org_code: {e}")
        logger.error(f"Error creating index on organismes_db.org_code: {e}")
        raise

    # Index 2: Index on counters_db for fast lookup
    try:
        counters_col = mongo.db["counters_db"]
        result = counters_col.create_index(
            [("org_code", ASCENDING), ("initials", ASCENDING)],
            name="org_code_initials_idx"
        )
        print(f"✅ Created index on counters_db (org_code, initials): {result}")
        logger.info("Created index on counters_db (org_code, initials)")
    except OperationFailure as e:
        if "already exists" in str(e):
            print("⚠️  Index already exists on counters_db")
            logger.info("Index already exists on counters_db")
        else:
            print(f"❌ Error creating index on counters_db: {e}")
            logger.error(f"Error creating index on counters_db: {e}")
            raise
    except PyMongoError as e:
        print(f"❌ Error creating index on counters_db: {e}")
        logger.error(f"Error creating index on counters_db: {e}")
        raise

    print("\n" + "="*70)
    print("✅ Matricule infrastructure initialization complete")
    print("="*70 + "\n")


if __name__ == "__main__":
    try:
        create_indexes()
    except Exception as e:  # noqa: BLE001
        print(f"\n❌ FATAL: Initialization failed: {e}")
        sys.exit(1)
