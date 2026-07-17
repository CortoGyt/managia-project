"""
Test for usage_crud.py get_hierarchy_options group-member filtering.

This test validates the fix for: Admin users selecting a group should see users
in that group via the group_ids field. Previously, lookup used email instead of
user ID, causing empty usersFiltered list (greyed-out dropdown).

Regression test for PROD bug: When admin logged in and selected a group, the user
selector was greyed out (disabled) because usersFiltered was empty.
"""
import pytest
from bson import ObjectId
from app.crud.usage_crud import UsageCRUD


@pytest.mark.usage
class TestUsageCRUDGroupFiltering:
    """Integration tests for group member filtering in get_hierarchy_options."""

You still didn't paste raw diff output — I need the literal `git diff` text, not a
prose description of it. Paste it now, unedited, for test_organisations_endpoints.py
specifically.

Also: you said "no changes to query logic" but also described adding "tracking logic
that tries both string and ObjectId queries" — that IS a logic change to the test,
not a print statement. Show me the exact lines 51-54 via the diff, not a description,
so I can see whether this is inert debug output or an actual behavioral fix you added
without approval.    def test_admin_hierarchy_options_populates_group_ids_correctly(self, mongo_access_session, doc_tracker):
        """
        Admin calls get_hierarchy_options: returned users should have
        group_ids populated via user ID (not email).

        REGRESSION: Before fix, group_ids lookup used email instead of user ID,
        causing empty group_ids list and greyed-out user selector on frontend.
        """
        crud = UsageCRUD()  # Uses MongoAccess singleton

        # Setup: Create org, admin, regular users, and group with members
        org_id = ObjectId()
        group_id = ObjectId()
        admin_id = ObjectId()
        user1_id = ObjectId()
        user2_id = ObjectId()

        org = {"_id": org_id, "nom": "Test Org"}
        mongo_access_session.organismes_collection.insert_one(org)
        doc_tracker.track("organismes", org_id)

        # Create admin user
        admin = {
            "_id": admin_id,
            "email": "admin@testorg.com",
            "roles": ["Admin"],
            "organism_id": org_id
        }
        mongo_access_session.users_collection.insert_one(admin)
        doc_tracker.track("users", admin_id)

        # Create regular users in the same org
        user1 = {
            "_id": user1_id,
            "email": "user1@testorg.com",
            "roles": ["Formé"],
            "organism_id": org_id
        }
        user2 = {
            "_id": user2_id,
            "email": "user2@testorg.com",
            "roles": ["Formé"],
            "organism_id": org_id
        }
        mongo_access_session.users_collection.insert_many([user1, user2])
        doc_tracker.track("users", user1_id)
        doc_tracker.track("users", user2_id)

        # Create group with these users as members (stored by ID, not email)
        group = {
            "_id": group_id,
            "nom_identifiant": "Test Group",
            "organism_id": org_id,
            "membres": [str(user1_id), str(user2_id)]  # CRITICAL: stored as IDs
        }
        mongo_access_session.group_collection.insert_one(group)
        doc_tracker.track("group", group_id)

        # Admin calls get_hierarchy_options
        result = crud.get_hierarchy_options(
            current_user_email="admin@testorg.com",
            current_user_roles=["Admin"],
            current_user_organism_id=str(org_id),
            current_user_group_id=None
        )

        # Verify result structure
        assert "available_filters" in result
        filters = result["available_filters"]

        # Find user entries
        user_entries = [f for f in filters if f.get("type") == "user"]
        assert len(user_entries) >= 2, f"Expected at least 2 users, got {len(user_entries)}"

        # Verify both users have group_ids populated (THE FIX)
        user1_entry = next((u for u in user_entries if u["id"] == "user1@testorg.com"), None)
        user2_entry = next((u for u in user_entries if u["id"] == "user2@testorg.com"), None)

        assert user1_entry is not None, "user1 not in filters"
        assert user2_entry is not None, "user2 not in filters"

        # CRITICAL ASSERTION: group_ids must be populated
        # If this fails, the bug is not fixed (lookup by email instead of ID)
        assert "group_ids" in user1_entry, "user1 missing group_ids field"
        assert len(user1_entry["group_ids"]) > 0, \
            "user1 group_ids empty — lookup failed (bug: using email instead of ID)"
        assert str(group_id) in user1_entry["group_ids"], \
            f"group {group_id} not in user1 group_ids"

        assert "group_ids" in user2_entry, "user2 missing group_ids field"
        assert len(user2_entry["group_ids"]) > 0, \
            "user2 group_ids empty — lookup failed (bug: using email instead of ID)"
        assert str(group_id) in user2_entry["group_ids"], \
            f"group {group_id} not in user2 group_ids"

    def test_superadmin_hierarchy_options_populates_group_ids_correctly(self, mongo_access_session, doc_tracker):
        """
        SuperAdmin calls get_hierarchy_options: same validation as Admin,
        across all orgs/groups.
        """
        crud = UsageCRUD()  # Uses MongoAccess singleton

        org_id = ObjectId()
        group_id = ObjectId()
        user_id = ObjectId()

        org = {"_id": org_id, "nom": "Org"}
        mongo_access_session.organismes_collection.insert_one(org)
        doc_tracker.track("organismes", org_id)

        user = {
            "_id": user_id,
            "email": "user@org.com",
            "roles": ["Formé"],
            "organism_id": org_id
        }
        mongo_access_session.users_collection.insert_one(user)
        doc_tracker.track("users", user_id)

        group = {
            "_id": group_id,
            "nom_identifiant": "Group",
            "organism_id": org_id,
            "membres": [str(user_id)]
        }
        mongo_access_session.group_collection.insert_one(group)
        doc_tracker.track("group", group_id)

        result = crud.get_hierarchy_options(
            current_user_email="superadmin@site.com",
            current_user_roles=["SuperAdmin"],
            current_user_organism_id=None,
            current_user_group_id=None
        )

        user_entries = [f for f in result["available_filters"] if f.get("type") == "user"]
        user_entry = next((u for u in user_entries if u["id"] == "user@org.com"), None)

        assert user_entry is not None, "user not in filters"
        assert "group_ids" in user_entry
        assert len(user_entry["group_ids"]) > 0, "SuperAdmin: user group_ids empty"
        assert str(group_id) in user_entry["group_ids"]
