#!/usr/bin/env python3
"""
PHASE 2 Verification Script - Verify migration_phase1.py changes

Checks:
1. No users have group_id field (removed in migration)
2. All sessions have status field (added in migration)
3. All indexes created successfully
4. Schema validation passes

Safety: Read-only. No changes to database.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.connector.connectorBDD import MongoAccess
from pymongo.errors import PyMongoError

def verify_users_no_group_id(mongo_access):
    """Verify group_id field removed from users_db"""
    try:
        users = mongo_access.users_collection

        # Check for any document with group_id
        count_with_group_id = users.count_documents({"group_id": {"$exists": True}})
        total_users = users.count_documents({})

        if count_with_group_id == 0:
            print("PASS: Users collection - no group_id fields found")
            return True
        else:
            print(f"FAIL: Users collection - {count_with_group_id} documents still have group_id")
            return False

    except PyMongoError as e:
        print(f"ERROR: Failed to verify users: {e}")
        return False

def verify_sessions_have_status(mongo_access):
    """Verify all sessions have status field"""
    try:
        sessions = mongo_access.sessions_collection

        # Check for documents without status
        count_without_status = sessions.count_documents({"status": {"$exists": False}})
        total_sessions = sessions.count_documents({})

        if count_without_status == 0:
            print(f"PASS: Sessions collection - all {total_sessions} documents have status field")
            return True
        else:
            print(f"FAIL: Sessions collection - {count_without_status} documents missing status")
            return False

    except PyMongoError as e:
        print(f"ERROR: Failed to verify sessions: {e}")
        return False

def verify_status_values(mongo_access):
    """Verify all status values are valid"""
    try:
        sessions = mongo_access.sessions_collection

        # Check for invalid status values
        invalid_statuses = sessions.find(
            {"status": {"$nin": ["En cours", "Terminé"]}}
        )
        invalid_list = list(invalid_statuses)

        if len(invalid_list) == 0:
            print("PASS: Sessions collection - all status values are valid")
            return True
        else:
            print(f"FAIL: Sessions collection - {len(invalid_list)} documents have invalid status")
            for doc in invalid_list[:5]:
                print(f"  - _id: {doc['_id']}, status: {doc.get('status')}")
            return False

    except PyMongoError as e:
        print(f"ERROR: Failed to verify status values: {e}")
        return False

def verify_indexes(mongo_access):
    """Verify all required indexes exist"""
    try:
        users_indexes = mongo_access.users_collection.index_information()
        sessions_indexes = mongo_access.sessions_collection.index_information()
        group_indexes = mongo_access.group_collection.index_information()

        checks = []

        # Check for email index on users
        has_email_index = any("email" in str(idx) for idx in users_indexes.values())
        print(f"{'PASS' if has_email_index else 'FAIL'}: Users email index exists")
        checks.append(has_email_index)

        # Check for group_id + status index on sessions
        has_group_status_index = any(
            "group_id" in str(idx) and "status" in str(idx)
            for idx in sessions_indexes.values()
        )
        print(f"{'PASS' if has_group_status_index else 'FAIL'}: Sessions (group_id, status) index exists")
        checks.append(has_group_status_index)

        # Check for organization_id + start_time index on sessions
        has_org_time_index = any(
            "organization_id" in str(idx) and "start_time" in str(idx)
            for idx in sessions_indexes.values()
        )
        print(f"{'PASS' if has_org_time_index else 'FAIL'}: Sessions (organization_id, start_time) index exists")
        checks.append(has_org_time_index)

        # Check for organization_id index on group
        has_group_org_index = any(
            "organization_id" in str(idx)
            for idx in group_indexes.values()
        )
        print(f"{'PASS' if has_group_org_index else 'FAIL'}: Group organization_id index exists")
        checks.append(has_group_org_index)

        return all(checks)

    except PyMongoError as e:
        print(f"ERROR: Failed to verify indexes: {e}")
        return False

def verify_group_id_link(mongo_access):
    """Verify group_id in sessions links to valid groups"""
    try:
        sessions = mongo_access.sessions_collection
        groups = mongo_access.group_collection

        # Get sample sessions with group_id
        sample_sessions = list(sessions.find({"group_id": {"$exists": True}}).limit(10))

        if len(sample_sessions) == 0:
            print("INFO: No sessions with group_id found (new system)")
            return True

        # Check if group_ids exist in group_db
        group_ids_from_sessions = set(str(s.get("group_id")) for s in sample_sessions if s.get("group_id"))

        valid_count = 0
        invalid_count = 0

        for group_id in group_ids_from_sessions:
            group = groups.find_one({"_id": group_id})
            if group:
                valid_count += 1
            else:
                invalid_count += 1

        if invalid_count == 0:
            print(f"PASS: All session group_ids link to valid groups ({valid_count} verified)")
            return True
        else:
            print(f"FAIL: {invalid_count}/{len(group_ids_from_sessions)} session group_ids are invalid")
            return False

    except Exception as e:
        print(f"ERROR: Failed to verify group_id links: {e}")
        return False

def main():
    """Run all verification checks"""
    print("\n" + "=" * 70)
    print("PHASE 2 VERIFICATION SCRIPT - MongoDB Schema Validation")
    print("=" * 70)
    print("")

    try:
        mongo_access = MongoAccess()
        print("Connected to MongoDB\n")

        print("VERIFICATION CHECKS:")
        print("-" * 70)

        results = []
        results.append(("Users group_id removed", verify_users_no_group_id(mongo_access)))
        results.append(("Sessions status field added", verify_sessions_have_status(mongo_access)))
        results.append(("Status values valid", verify_status_values(mongo_access)))
        results.append(("Indexes created", verify_indexes(mongo_access)))
        results.append(("Group_id links valid", verify_group_id_link(mongo_access)))

        # Summary
        print("\n" + "=" * 70)
        passed = sum(1 for _, result in results if result)
        total = len(results)
        print(f"RESULTS: {passed}/{total} checks passed")

        if passed == total:
            print("STATUS: Migration successful - all checks passed")
        else:
            print("STATUS: Migration incomplete or invalid - see details above")
        print("=" * 70)

        return 0 if passed == total else 1

    except Exception as e:
        print(f"\nERROR: Verification failed: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
