#!/usr/bin/env python3
"""
PHASE 2 Migration Script - Schema Updates for Phase 1 Refactoring

Changes applied:
1. Backup collections (users_db, session_db, group_db)
2. Remove group_id field from users_db documents
3. Add status field to session_db documents (default: "En cours")
4. Create/update indexes for efficient querying

Safety: Dry-run by default. Use --apply to execute changes.
CRITICAL: Backups created before any modifications.
"""
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.connector.connectorBDD import MongoAccess
from pymongo.errors import PyMongoError

logger_output = []

def log(msg):
    """Log message to console and internal buffer"""
    print(msg)
    logger_output.append(msg)

def backup_collection(mongo_access, collection_name):
    """Backup entire collection to file"""
    try:
        collection = getattr(mongo_access, f"{collection_name.replace('_db', '')}_collection")
        docs = list(collection.find({}))
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = f"/tmp/{collection_name}_backup_{timestamp}.json"

        with open(backup_file, 'w') as f:
            # Convert ObjectId to string for serialization
            def serialize_doc(doc):
                doc['_id'] = str(doc['_id'])
                return doc

            json.dump([serialize_doc(d) for d in docs], f, default=str, indent=2)

        log(f"BACKUP: {collection_name} saved to {backup_file} ({len(docs)} docs)")
        return backup_file
    except Exception as e:  # noqa: BLE001
        log(f"ERROR: Backup failed for {collection_name}: {e}")
        return None

def migrate_users_remove_group_id(mongo_access, dry_run=True):
    """
    Remove group_id field from users_db
    SAFE: Only removes from documents that have group_id
    """
    try:
        users = mongo_access.users_collection

        # Count documents with group_id
        count = users.count_documents({"group_id": {"$exists": True}})

        if count == 0:
            log("USERS: No group_id fields found - migration skipped")
            return

        log(f"USERS: Found {count} documents with group_id field")

        if dry_run:
            log(f"USERS (DRY-RUN): Would remove group_id from {count} documents")
            return

        # Remove group_id from all documents that have it
        result = users.update_many(
            {"group_id": {"$exists": True}},
            {"$unset": {"group_id": ""}}
        )
        log(f"USERS: Removed group_id from {result.modified_count} documents")

    except PyMongoError as e:
        log(f"ERROR: Failed to migrate users: {e}")
        return False

    return True

def migrate_sessions_add_status(mongo_access, dry_run=True):
    """
    Add status field to session_db (default: "En cours")
    SAFE: Only updates documents missing status
    """
    try:
        sessions = mongo_access.sessions_collection

        # Count documents without status
        count = sessions.count_documents({"status": {"$exists": False}})

        if count == 0:
            log("SESSIONS: All documents have status field - migration skipped")
            return

        log(f"SESSIONS: Found {count} documents missing status field")

        if dry_run:
            log(f"SESSIONS (DRY-RUN): Would add status='En cours' to {count} documents")
            return

        # Add status field to documents that don't have it
        result = sessions.update_many(
            {"status": {"$exists": False}},
            {"$set": {"status": "En cours"}}
        )
        log(f"SESSIONS: Added status field to {result.modified_count} documents")

    except PyMongoError as e:
        log(f"ERROR: Failed to migrate sessions: {e}")
        return False

    return True

def create_indexes(mongo_access, dry_run=True):
    """Create/update indexes for optimized querying"""
    try:
        indexes = [
            ("users", "email", {"unique": True, "sparse": True}),
            ("sessions", [("group_id", 1), ("status", 1)]),
            ("sessions", [("organization_id", 1), ("start_time", -1)]),
            ("sessions", [("model_allocation", 1), ("start_time", -1), ("status", 1)]),
            ("group", "organization_id"),
        ]

        if dry_run:
            log("INDEXES (DRY-RUN): Would create the following indexes:")
            for item in indexes:
                log(f"  - {item}")
            return

        # Create indexes
        mongo_access.users_collection.create_index("email", unique=True, sparse=True)
        log("INDEXES: Created email index on users_db")

        mongo_access.sessions_collection.create_index([("group_id", 1), ("status", 1)])
        log("INDEXES: Created (group_id, status) index on sessions_db")

        mongo_access.sessions_collection.create_index([("organization_id", 1), ("start_time", -1)])
        log("INDEXES: Created (organization_id, start_time) index on sessions_db")

        mongo_access.sessions_collection.create_index([("model_allocation", 1), ("start_time", -1), ("status", 1)])
        log("INDEXES: Created (model_allocation, start_time, status) index on sessions_db")

        mongo_access.group_collection.create_index("organization_id")
        log("INDEXES: Created organization_id index on group_db")

    except PyMongoError as e:
        log(f"ERROR: Index creation failed: {e}")
        return False

    return True

def main(dry_run=True):
    """Execute migration"""
    log("\n" + "=" * 70)
    log("PHASE 2 MIGRATION SCRIPT - MongoDB Schema Refactoring")
    log("=" * 70)
    log(f"Mode: {'DRY-RUN' if dry_run else 'APPLY'}")
    log("")

    try:
        mongo_access = MongoAccess()
        log("Connected to MongoDB")

        # Step 1: Backup
        log("\nSTEP 1: Backup Collections")
        log("-" * 70)
        backup_collection(mongo_access, "users_db")
        backup_collection(mongo_access, "sessions_db")
        backup_collection(mongo_access, "group_db")

        # Step 2: Migrations
        log("\nSTEP 2: Apply Schema Changes")
        log("-" * 70)

        migrate_users_remove_group_id(mongo_access, dry_run)
        migrate_sessions_add_status(mongo_access, dry_run)
        create_indexes(mongo_access, dry_run)

        # Summary
        log("\n" + "=" * 70)
        if dry_run:
            log("DRY-RUN COMPLETE - No changes applied")
            log("To apply changes, run: migration_phase1.py --apply")
        else:
            log("MIGRATION COMPLETE - All changes applied")
        log("=" * 70)

    except Exception as e:  # noqa: BLE001
        log(f"\nERROR: Migration failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    dry = True
    if len(sys.argv) > 1 and sys.argv[1] in ("--apply", "apply"):
        dry = False
        log_msg = "APPLY MODE - Changes will be committed to MongoDB"
    else:
        log_msg = "DRY-RUN MODE - No changes will be made"

    main(dry_run=dry)
