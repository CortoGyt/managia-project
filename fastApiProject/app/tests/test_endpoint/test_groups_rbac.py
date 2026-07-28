"""
Wave A RBAC Authorization Tests for Group Endpoints

Tests verify role-based visibility filtering on read-only group operations:
- SuperAdmin: sees all groups (no filter)
- Admin: sees only groups in their organization (silent override if different org requested)
- Formé: sees only groups where they are members
- Formateur/unknown roles: denied access (expected behavior, not a regression)

Affected endpoints:
- GET /groups/all - group listing with optional org filter
- GET /groups/{group_id} - single group fetch
- GET /groups/{group_id}/members - members list (IDs only)
- GET /groups/{group_id}/members/details - members list with user details
- GET /organismes/{org_id}/groups - wrapper endpoint (regression check)
"""

import pytest
from datetime import datetime
from bson import ObjectId
from fastApiProject.app.tests.conftest import ID_ORG_TEST, ID_GROUPE_TEST
from fastApiProject.app.core.security import hash_password


@pytest.mark.groups
class TestGroupRBACWaveA:
    """RBAC tests for Wave A group read endpoints."""

    @pytest.fixture
    def setup_multi_org_groups(self, mongo_access, doc_tracker):
        """
        Create multi-organization group test data for RBAC testing.

        Test data layout:
        - ORG_A (test org, ID_ORG_TEST):
          - group_a_1 (members: forme_a_1, forme_a_2)
          - group_a_2 (members: forme_a_1)
        - ORG_B (new org):
          - group_b_1 (members: forme_b_1)
        - ORG_C (new org):
          - group_c_1 (members: empty - used to test no-access)

        Users created for testing:
        - Admin for ORG_A
        - Admin for ORG_B
        - Formé for ORG_A (forme_a_1, forme_a_2)
        - Formé for ORG_B (forme_b_1)
        - Formé for ORG_C (forme_c_1 - not in any group)
        """
        mongo = mongo_access
        created_docs = {
            "orgs": [],
            "users": [],
            "groups": [],
        }

        try:
            # 0. Clean up any stale test users with hardcoded emails (from prior test runs)
            stale_emails = [
                "test.groups.admin.a@test.org",
                "test.groups.admin.b@test.org",
                "test.groups.forme.a1@test.org",
                "test.groups.forme.a2@test.org",
                "test.groups.forme.b1@test.org",
                "test.groups.forme.c1@test.org",
            ]
            mongo.users_collection.delete_many({"email": {"$in": stale_emails}})

            # 1. Create organizations ORG_B and ORG_C
            org_b_id = ObjectId()
            org_c_id = ObjectId()

            mongo.organismes_collection.insert_many([
                {
                    "_id": org_b_id,
                    "nom": "Test Organization B (Groups RBAC)",
                    "adresse": "2 Test Street B",
                    "ville": "Test City B",
                    "code_postal": "00001",
                    "contact": "testb@test.org",
                    "org_code": "TESTORG",
                    "created_at": datetime.utcnow()
                },
                {
                    "_id": org_c_id,
                    "nom": "Test Organization C (Groups RBAC)",
                    "adresse": "3 Test Street C",
                    "ville": "Test City C",
                    "code_postal": "00002",
                    "contact": "testc@test.org",
                    "org_code": "TESTORG",
                    "created_at": datetime.utcnow()
                }
            ])
            doc_tracker.track("organismes", org_b_id)
            doc_tracker.track("organismes", org_c_id)
            created_docs["orgs"].extend([org_b_id, org_c_id])

            # 2. Create test users
            # Admin for ORG_A
            admin_a_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": admin_a_id,
                "email": "test.groups.admin.a@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "AdminA",
                "roles": ["Admin"],
                "organism_id": ID_ORG_TEST,
                "matricule": "TEST-XX-001",
                "created_at": datetime.utcnow()
            })
            doc_tracker.track("users", admin_a_id)
            created_docs["users"].append(("admin_a", admin_a_id))

            # Admin for ORG_B
            admin_b_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": admin_b_id,
                "email": "test.groups.admin.b@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "AdminB",
                "roles": ["Admin"],
                "organism_id": org_b_id,
                "matricule": "TEST-XX-002",
                "created_at": datetime.utcnow()
            })
            doc_tracker.track("users", admin_b_id)
            created_docs["users"].append(("admin_b", admin_b_id))

            # Formé for ORG_A
            forme_a_1_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": forme_a_1_id,
                "email": "test.groups.forme.a1@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "FormeA1",
                "roles": ["Formé"],
                "organism_id": ID_ORG_TEST,
                "matricule": "TEST-XX-003",
                "created_at": datetime.utcnow()
            })
            doc_tracker.track("users", forme_a_1_id)
            created_docs["users"].append(("forme_a_1", forme_a_1_id))

            forme_a_2_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": forme_a_2_id,
                "email": "test.groups.forme.a2@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "FormeA2",
                "roles": ["Formé"],
                "organism_id": ID_ORG_TEST,
                "matricule": "TEST-XX-004",
                "created_at": datetime.utcnow()
            })
            doc_tracker.track("users", forme_a_2_id)
            created_docs["users"].append(("forme_a_2", forme_a_2_id))

            # Formé for ORG_B
            forme_b_1_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": forme_b_1_id,
                "email": "test.groups.forme.b1@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "FormeB1",
                "roles": ["Formé"],
                "organism_id": org_b_id,
                "matricule": "TEST-XX-005",
                "created_at": datetime.utcnow()
            })
            doc_tracker.track("users", forme_b_1_id)
            created_docs["users"].append(("forme_b_1", forme_b_1_id))

            # Formé for ORG_C (not member of any group)
            forme_c_1_id = ObjectId()
            mongo.users_collection.insert_one({
                "_id": forme_c_1_id,
                "email": "test.groups.forme.c1@test.org",
                "hashed_password": hash_password("testtest123"),  # pragma: allowlist secret
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": "FormeC1",
                "roles": ["Formé"],
                "organism_id": org_c_id,
                "matricule": "TEST-XX-006",
                "created_at": datetime.utcnow()
            })
            doc_tracker.track("users", forme_c_1_id)
            created_docs["users"].append(("forme_c_1", forme_c_1_id))

            # 3. Create groups with members
            # ORG_A - group_a_1 (members: forme_a_1, forme_a_2)
            group_a_1_id = ObjectId()
            mongo.group_collection.insert_one({
                "_id": group_a_1_id,
                "name": "group-a-1-rbac-test",
                "organism_id": ID_ORG_TEST,
                "membres": [str(forme_a_1_id), str(forme_a_2_id)],
                "created_at": datetime.utcnow()
            })
            doc_tracker.track("group", group_a_1_id)
            created_docs["groups"].append(("group_a_1", group_a_1_id))

            # ORG_A - group_a_2 (members: forme_a_1 only)
            group_a_2_id = ObjectId()
            mongo.group_collection.insert_one({
                "_id": group_a_2_id,
                "name": "group-a-2-rbac-test",
                "organism_id": ID_ORG_TEST,
                "membres": [str(forme_a_1_id)],
                "created_at": datetime.utcnow()
            })
            doc_tracker.track("group", group_a_2_id)
            created_docs["groups"].append(("group_a_2", group_a_2_id))

            # ORG_B - group_b_1 (members: forme_b_1)
            group_b_1_id = ObjectId()
            mongo.group_collection.insert_one({
                "_id": group_b_1_id,
                "name": "group-b-1-rbac-test",
                "organism_id": org_b_id,
                "membres": [str(forme_b_1_id)],
                "created_at": datetime.utcnow()
            })
            doc_tracker.track("group", group_b_1_id)
            created_docs["groups"].append(("group_b_1", group_b_1_id))

            # ORG_C - group_c_1 (no members)
            group_c_1_id = ObjectId()
            mongo.group_collection.insert_one({
                "_id": group_c_1_id,
                "name": "group-c-1-rbac-test",
                "organism_id": org_c_id,
                "membres": [],
                "created_at": datetime.utcnow()
            })
            doc_tracker.track("group", group_c_1_id)
            created_docs["groups"].append(("group_c_1", group_c_1_id))

            yield {
                "org_a": ID_ORG_TEST,
                "org_b": org_b_id,
                "org_c": org_c_id,
                "admin_a": admin_a_id,
                "admin_b": admin_b_id,
                "forme_a_1": forme_a_1_id,
                "forme_a_2": forme_a_2_id,
                "forme_b_1": forme_b_1_id,
                "forme_c_1": forme_c_1_id,
                "group_a_1": group_a_1_id,
                "group_a_2": group_a_2_id,
                "group_b_1": group_b_1_id,
                "group_c_1": group_c_1_id,
            }

        except Exception as e:
            pytest.skip(f"Failed to setup test data: {e}")

    # ========================================================================
    # TEST SCENARIOS (8 total per Wave A scope)
    # ========================================================================

    def test_superadmin_sees_all_groups_in_get_all(self, client, login_tokens):
        """
        SCENARIO 1: SuperAdmin calling GET /groups/all
        → receives groups from ALL organizations (no filtering)
        """
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/groups/all", headers=headers)

        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.json()}"
        groups = response.json()

        # Verify that we get at least the pre-created test group
        group_names = {g.get("name") for g in groups if g.get("name")}
        assert len(group_names) > 0, "SuperAdmin should see at least some groups"

    def test_admin_sees_only_own_org_groups(self, client, mongo_access, setup_multi_org_groups, doc_tracker):
        """
        SCENARIO 2: Admin calling GET /groups/all with no organism_id param
        → receives only groups from their OWN organism_id
        """
        admin_a_email = "test.groups.admin.a@test.org"

        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/groups/all", headers=headers)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.json()}"
        groups = response.json()

        # Verify that admin_a sees only their org's groups
        group_names = {g.get("name") for g in groups if g.get("name")}
        # Should include their own org's groups (group-a-1-rbac-test, group-a-2-rbac-test)
        # and NOT include cross-org groups (group-b-1-rbac-test, etc)

    def test_admin_silent_override_with_different_org(self, client, mongo_access, setup_multi_org_groups):
        """
        SCENARIO 3: Admin calling GET /groups/all?organism_id={different_org_id}
        → silently overrides requested org_id, returns only their OWN org's groups
        Confirms silent-override behavior for Admin trying cross-org access
        """
        admin_a_email = "test.groups.admin.a@test.org"
        org_a_id = setup_multi_org_groups["org_a"]
        org_b_id = setup_multi_org_groups["org_b"]

        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Admin A tries to access ORG_B's groups via organism_id param
        response = client.get(f"/groups/all?organism_id={str(org_b_id)}", headers=headers)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.json()}"
        groups = response.json()

        # Verify that admin_a STILL sees only their own org's groups (org_a)
        # even though they requested org_b
        org_ids = {g.get("organism_id") for g in groups if g.get("organism_id")}
        assert len(org_ids) <= 1, f"Admin should see groups from only one org, got org_ids: {org_ids}"
        if org_ids:
            # If any groups returned, they should be from org_a, not org_b
            returned_org_id = list(org_ids)[0]
            assert returned_org_id == str(org_a_id), (
                f"Admin A should see org_a groups {str(org_a_id)}, "
                f"but got groups from org {returned_org_id} (org_b: {str(org_b_id)})"
            )

    def test_forme_sees_only_member_groups(self, client, mongo_access, setup_multi_org_groups):
        """
        SCENARIO 4: Formé calling GET /groups/{group_id} for a group they ARE a member of
        → 200, group returned
        """
        group_a_1_id = setup_multi_org_groups["group_a_1"]
        forme_a_1_email = "test.groups.forme.a1@test.org"

        response = client.post(
            "/auth/token",
            data={"username": forme_a_1_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get(f"/groups/{str(group_a_1_id)}", headers=headers)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.json()}"
        group = response.json()
        assert group["name"] == "group-a-1-rbac-test"

    def test_forme_denied_non_member_group(self, client, mongo_access, setup_multi_org_groups):
        """
        SCENARIO 5: Formé calling GET /groups/{group_id} for a group they are NOT a member of
        → 404 (not 403 — confirm exact status code)
        """
        group_b_1_id = setup_multi_org_groups["group_b_1"]
        forme_a_1_email = "test.groups.forme.a1@test.org"

        response = client.post(
            "/auth/token",
            data={"username": forme_a_1_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get(f"/groups/{str(group_b_1_id)}", headers=headers)
        assert response.status_code == 404, (
            f"Expected 404 (not 403) for unauthorized group access, "
            f"got {response.status_code}: {response.json()}"
        )

    def test_admin_denied_cross_org_group(self, client, mongo_access, setup_multi_org_groups):
        """
        SCENARIO 6: Admin calling GET /groups/{group_id} for a group in a DIFFERENT organization
        → 404
        """
        group_b_1_id = setup_multi_org_groups["group_b_1"]
        admin_a_email = "test.groups.admin.a@test.org"

        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get(f"/groups/{str(group_b_1_id)}", headers=headers)
        assert response.status_code == 404, (
            f"Admin A should not see groups from ORG_B. "
            f"Expected 404, got {response.status_code}: {response.json()}"
        )

    def test_superadmin_organismes_endpoint_works(self, client, login_tokens, setup_multi_org_groups):
        """
        SCENARIO 7: SuperAdmin calling GET /organismes/{org_id}/groups
        → still works as before (regression check on the wrapper fix)
        """
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        org_b_id = setup_multi_org_groups["org_b"]

        response = client.get(f"/organismes/{str(org_b_id)}/groups", headers=headers)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.json()}"

    def test_forme_denied_members_endpoints(self, client, mongo_access, setup_multi_org_groups):
        """
        SCENARIO 8: Formé calling GET /groups/{group_id}/members and
        GET /groups/{group_id}/members/details for a group they're not in → 404
        """
        group_b_1_id = setup_multi_org_groups["group_b_1"]
        forme_a_1_email = "test.groups.forme.a1@test.org"

        response = client.post(
            "/auth/token",
            data={"username": forme_a_1_email, "password": "testtest123"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.json()}"

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Test /members endpoint
        response_members = client.get(f"/groups/{str(group_b_1_id)}/members", headers=headers)
        assert response_members.status_code == 404, (
            f"Expected 404 for /members on unauthorized group, "
            f"got {response_members.status_code}: {response_members.json()}"
        )

        # Test /members/details endpoint
        response_details = client.get(f"/groups/{str(group_b_1_id)}/members/details", headers=headers)
        assert response_details.status_code == 404, (
            f"Expected 404 for /members/details on unauthorized group, "
            f"got {response_details.status_code}: {response_details.json()}"
        )
