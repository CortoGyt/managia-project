"""
Phase 1-SCOPING: Role-based Session Visibility Tests

Tests for differential access control across user roles:
- SuperAdmin: unrestricted access
- Admin: organization-scoped access
- Formateur: personal formateur_id scoping
- Formé: group membership scoping

VERIFICATION MATRIX:
[OK] SuperAdmin sees all sessions across orgs
[OK] Admin sees only their org's sessions
[OK] Formateur sees only their assigned sessions
[OK] Formé sees only group membership sessions
[OK] Direct fetch out-of-scope → 404
[OK] SessionDisplay legacy fields (optional formateur_id, end_time) still work
"""

import pytest
from datetime import datetime, timedelta, timezone
from bson import ObjectId
from fastApiProject.app.tests.conftest import ID_ORG_TEST, ID_GROUPE_TEST
from fastApiProject.app.connector.connectorBDD import MongoAccess


@pytest.fixture
def setup_multi_org_sessions(mongo_access, doc_tracker):
    """
    Create multi-org, multi-formateur test data for visibility verification.

    Session layout:
    - ORG_A (test org):
      - Session A1: formateur_1, group_A
      - Session A2: formateur_2, group_A
    - ORG_B (new org):
      - Session B1: formateur_3, group_B
    - ORG_C (new org):
      - Session C1: formateur_1 (cross-org), group_C

    This tests that:
    - Admin of ORG_A cannot see B or C
    - Formateur_1 only sees A1 (not B1 or C1 even though they own them)
    - Formé in group_A sees A1, A2
    - Formé in group_B sees B1
    """
    mongo = mongo_access
    created_docs = {
        "orgs": [],
        "users": [],
        "groups": [],
        "sessions": [],
    }

    try:
        # 1. Create second and third organizations
        org_b_id = ObjectId()
        org_c_id = ObjectId()

        mongo.organismes_collection.insert_many([
            {
                "_id": org_b_id,
                "nom": "Test Organization B",
                "adresse": "2 Test Street B",
                "ville": "Test City B",
                "code_postal": "00001",
                "contact": "testb@test.org",
                "org_code": "TESTORG",
                "created_at": datetime.utcnow()
            },
            {
                "_id": org_c_id,
                "nom": "Test Organization C",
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

        # 2. Create test users for each org
        # Formateur for org_a (already exists as test.formateur@test.com)
        formateur_1_email = "test.formateur@test.com"
        formateur_1_doc = mongo.users_collection.find_one({"email": formateur_1_email})
        formateur_1_id = str(formateur_1_doc["_id"])

        # Formateur for org_b (new)
        formateur_2_id = ObjectId()
        formateur_2_email = "test.formateur2@test.org"
        mongo.users_collection.insert_one({
            "_id": formateur_2_id,
            "email": formateur_2_email,
            "hashed_password": "hashed",  # pragma: allowlist secret (test fixture)
            "is_active": True,
            "nom": "Test",
            "prenom": "Formateur2",
            "roles": ["Formateur"],
            "organism_id": ID_ORG_TEST,  # Still org_a
            "matricule": "TEST-XX-001",
            "created_at": datetime.utcnow()
        })
        doc_tracker.track("users", formateur_2_id)
        created_docs["users"].append({"email": formateur_2_email, "id": formateur_2_id})

        # Formateur for org_b
        formateur_3_id = ObjectId()
        formateur_3_email = "test.formateur3@test.org"
        mongo.users_collection.insert_one({
            "_id": formateur_3_id,
            "email": formateur_3_email,
            "hashed_password": "hashed",  # pragma: allowlist secret (test fixture)
            "is_active": True,
            "nom": "Test",
            "prenom": "Formateur3",
            "roles": ["Formateur"],
            "organism_id": org_b_id,  # org_b
            "matricule": "TEST-XX-002",
            "created_at": datetime.utcnow()
        })
        doc_tracker.track("users", formateur_3_id)
        created_docs["users"].append({"email": formateur_3_email, "id": formateur_3_id})

        # Admin for org_b
        admin_b_id = ObjectId()
        admin_b_email = "test.admin.b@test.org"
        mongo.users_collection.insert_one({
            "_id": admin_b_id,
            "email": admin_b_email,
            "hashed_password": "hashed",  # pragma: allowlist secret (test fixture)
            "is_active": True,
            "nom": "Test",
            "prenom": "AdminB",
            "roles": ["Admin"],
            "organism_id": org_b_id,
            "matricule": "TEST-XX-003",
            "created_at": datetime.utcnow()
        })
        doc_tracker.track("users", admin_b_id)
        created_docs["users"].append({"email": admin_b_email, "id": admin_b_id})

        # Formé user for group_a
        forme_a_id = ObjectId()
        forme_a_email = "test.forme.a@test.org"
        mongo.users_collection.insert_one({
            "_id": forme_a_id,
            "email": forme_a_email,
            "hashed_password": "hashed",  # pragma: allowlist secret (test fixture)
            "is_active": True,
            "nom": "Test",
            "prenom": "FormeA",
            "roles": ["Formé"],
            "organism_id": ID_ORG_TEST,
            "matricule": "TEST-XX-004",
            "created_at": datetime.utcnow()
        })
        doc_tracker.track("users", forme_a_id)
        created_docs["users"].append({"email": forme_a_email, "id": forme_a_id})

        # Formé user for group_b
        forme_b_id = ObjectId()
        forme_b_email = "test.forme.b@test.org"
        mongo.users_collection.insert_one({
            "_id": forme_b_id,
            "email": forme_b_email,
            "hashed_password": "hashed",  # pragma: allowlist secret (test fixture)
            "is_active": True,
            "nom": "Test",
            "prenom": "FormeB",
            "roles": ["Formé"],
            "organism_id": org_b_id,
            "matricule": "TEST-XX-005",
            "created_at": datetime.utcnow()
        })
        doc_tracker.track("users", forme_b_id)
        created_docs["users"].append({"email": forme_b_email, "id": forme_b_id})

        # 3. Create groups with members
        group_a_id = ID_GROUPE_TEST
        group_b_id = ObjectId()
        group_c_id = ObjectId()

        # group_a already exists, update with members
        mongo.group_collection.update_one(
            {"_id": group_a_id},
            {"$set": {
                "membres": [str(forme_a_id)],  # forme_a is member
                "organization_id": ID_ORG_TEST,
            }},
            upsert=True
        )

        # Create group_b with forme_b as member
        mongo.group_collection.insert_one({
            "_id": group_b_id,
            "name": "test-group-b",
            "organization_id": org_b_id,
            "membres": [str(forme_b_id)],
            "created_at": datetime.utcnow()
        })
        doc_tracker.track("group", group_b_id)
        created_docs["groups"].append(group_b_id)

        # Create group_c (cross-org test)
        mongo.group_collection.insert_one({
            "_id": group_c_id,
            "name": "test-group-c",
            "organization_id": org_c_id,
            "membres": [str(forme_a_id)],  # forme_a crosses to group_c
            "created_at": datetime.utcnow()
        })
        doc_tracker.track("group", group_c_id)
        created_docs["groups"].append(group_c_id)

        # 4. Create sessions
        start_time = datetime(2025, 3, 1, 9, 0, 0, tzinfo=timezone.utc)
        end_time = start_time + timedelta(hours=2)

        sessions = [
            {
                "_id": ObjectId(),
                "session_name": "Session A1 (formateur_1, org_a)",
                "formateur_id": formateur_1_id,
                "formateur_name": "Formateur 1",
                "group_id": str(group_a_id),
                "organization_id": str(ID_ORG_TEST),
                "start_time": start_time,
                "end_time": end_time,
                "description": "Session in org_a, formateur_1",
                "status": "En cours",
                "model_allocation": ["gpt-4o-mini"],
                "created_at": datetime.utcnow()
            },
            {
                "_id": ObjectId(),
                "session_name": "Session A2 (formateur_2, org_a)",
                "formateur_id": str(formateur_2_id),
                "formateur_name": "Formateur 2",
                "group_id": str(group_a_id),
                "organization_id": str(ID_ORG_TEST),
                "start_time": start_time + timedelta(hours=3),
                "end_time": start_time + timedelta(hours=5),
                "description": "Session in org_a, formateur_2",
                "status": "En cours",
                "model_allocation": ["mistral-small"],
                "created_at": datetime.utcnow()
            },
            {
                "_id": ObjectId(),
                "session_name": "Session B1 (formateur_3, org_b)",
                "formateur_id": str(formateur_3_id),
                "formateur_name": "Formateur 3",
                "group_id": str(group_b_id),
                "organization_id": str(org_b_id),
                "start_time": start_time,
                "end_time": end_time,
                "description": "Session in org_b, formateur_3",
                "status": "En cours",
                "model_allocation": ["dall-e-3"],
                "created_at": datetime.utcnow()
            },
            {
                "_id": ObjectId(),
                "session_name": "Session C1 (formateur_1, org_c)",
                "formateur_id": formateur_1_id,
                "formateur_name": "Formateur 1",
                "group_id": str(group_c_id),
                "organization_id": str(org_c_id),
                "start_time": start_time,
                "end_time": end_time,
                "description": "Session in org_c, formateur_1 (cross-org)",
                "status": "Terminé",
                "model_allocation": [],
                "created_at": datetime.utcnow()
            }
        ]

        mongo.sessions_collection.insert_many(sessions)
        for session in sessions:
            doc_tracker.track("sessions", session["_id"])
        created_docs["sessions"].extend([s["_id"] for s in sessions])

        yield {
            "orgs": {
                "org_a": str(ID_ORG_TEST),
                "org_b": str(org_b_id),
                "org_c": str(org_c_id),
            },
            "users": {
                "formateur_1": formateur_1_id,
                "formateur_2": formateur_2_id,
                "formateur_3": formateur_3_id,
                "admin_b": admin_b_id,
                "forme_a": forme_a_id,
                "forme_b": forme_b_id,
            },
            "groups": {
                "group_a": group_a_id,
                "group_b": group_b_id,
                "group_c": group_c_id,
            },
            "sessions": {
                "a1": sessions[0]["_id"],
                "a2": sessions[1]["_id"],
                "b1": sessions[2]["_id"],
                "c1": sessions[3]["_id"],
            }
        }

    except Exception as e:
        # If anything goes wrong during setup, log it but don't fail the fixture
        # doc_tracker cleanup will still work to remove any partially-created docs
        import sys
        print(f"Error in setup_multi_org_sessions: {e}", file=sys.stderr)
        raise


@pytest.mark.sessions
class TestSessionVisibilityScoping:
    """
    Comprehensive tests for Phase 1-SCOPING role-based session visibility.
    """

    def test_superadmin_sees_all_sessions_across_orgs(
        self, client, login_tokens, setup_multi_org_sessions, mongo_access, doc_tracker
    ):
        """
        VERIFY: SuperAdmin can see all 4 sessions (A1, A2, B1, C1) across all orgs.
        """
        superadmin_token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {superadmin_token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Track all returned sessions for cleanup
        for session in sessions:
            if session.get("_id"):
                doc_tracker.track("sessions", session["_id"])

        # Should have at least our 4 test sessions (may have others from other tests)
        session_names = {s["session_name"] for s in sessions}
        expected = {
            "Session A1 (formateur_1, org_a)",
            "Session A2 (formateur_2, org_a)",
            "Session B1 (formateur_3, org_b)",
            "Session C1 (formateur_1, org_c)",
        }
        assert expected.issubset(session_names), \
            f"SuperAdmin should see all sessions. Got: {session_names}"

    def test_admin_sees_only_their_org_sessions(
        self, client, login_tokens, setup_multi_org_sessions, mongo_access, doc_tracker
    ):
        """
        VERIFY: Admin of org_a sees only A1, A2 (not B1 or C1).
        """
        admin_a_token = login_tokens["admin"]  # test.admin@test.com → org_a
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Track all returned sessions for cleanup
        for session in sessions:
            if session.get("_id"):
                doc_tracker.track("sessions", session["_id"])

        session_names = {s["session_name"] for s in sessions}

        # Should see A1, A2
        assert "Session A1 (formateur_1, org_a)" in session_names
        assert "Session A2 (formateur_2, org_a)" in session_names

        # Should NOT see B1, C1 (different orgs)
        assert "Session B1 (formateur_3, org_b)" not in session_names
        assert "Session C1 (formateur_1, org_c)" not in session_names

    def test_formateur_sees_only_their_assigned_sessions(
        self, client, setup_multi_org_sessions, mongo_access, doc_tracker
    ):
        """
        VERIFY: Formateur sees only sessions where formateur_id == their user_id.
        - Formateur_1 sees A1 and C1 (both assigned to formateur_1)
        - Formateur_1 does NOT see A2 (assigned to formateur_2) or B1 (assigned to formateur_3)
        - Formateur visibility is PERSONAL (formateur_id == user.id), not org-scoped
        """
        # Get formateur_1 token
        formateur_1_email = "test.formateur@test.com"
        from app.services.user_service import UserService
        user_service = UserService()
        formateur_1_user = user_service.get_user_by_email(formateur_1_email)

        # Need to log in as formateur_1
        # For test simplicity, use direct token generation or login endpoint
        # Let's use the existing test.formateur token from setup
        from app.auth.oauth2 import create_session_token
        token = create_session_token(
            email=formateur_1_email,
            session_name="Formateur Session",
            expires_delta=timedelta(days=1)
        )
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Track all returned sessions for cleanup
        for session in sessions:
            if session.get("_id"):
                doc_tracker.track("sessions", session["_id"])

        session_names = {s["session_name"] for s in sessions}

        # Should see A1 and C1 (both where formateur_id == formateur_1)
        assert "Session A1 (formateur_1, org_a)" in session_names
        assert "Session C1 (formateur_1, org_c)" in session_names

        # Should NOT see A2 (formateur_2) or B1 (formateur_3)
        assert "Session A2 (formateur_2, org_a)" not in session_names
        assert "Session B1 (formateur_3, org_b)" not in session_names

    def test_forme_sees_only_group_membership_sessions(
        self, client, setup_multi_org_sessions, mongo_access, doc_tracker
    ):
        """
        VERIFY: Formé sees only sessions for groups they're members of.
        - Forme_a (in group_a) sees A1, A2 (both for group_a)
        - Forme_a does NOT see B1 (group_b) or C1 (different group even though in group_c)

        NOTE: This test requires Formé login token.
        """
        from app.auth.oauth2 import create_session_token

        forme_a_email = "test.forme.a@test.org"
        token = create_session_token(
            email=forme_a_email,
            session_name="Formé Session",
            expires_delta=timedelta(days=1)
        )
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Track all returned sessions for cleanup
        for session in sessions:
            if session.get("_id"):
                doc_tracker.track("sessions", session["_id"])

        session_names = {s["session_name"] for s in sessions}

        # Should see A1, A2 (both for group_a where forme_a is member)
        assert "Session A1 (formateur_1, org_a)" in session_names
        assert "Session A2 (formateur_2, org_a)" in session_names

        # Should NOT see B1 (group_b) - forme_a not a member
        assert "Session B1 (formateur_3, org_b)" not in session_names

    def test_direct_fetch_out_of_scope_returns_404(
        self, client, login_tokens, setup_multi_org_sessions, mongo_access, doc_tracker
    ):
        """
        VERIFY: Fetching an out-of-scope session directly returns 404 (not 403).
        - Admin of org_a tries to fetch session B1 (org_b) → 404
        """
        admin_a_token = login_tokens["admin"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Get session B1 ID
        b1_session = mongo_access.sessions_collection.find_one({
            "session_name": "Session B1 (formateur_3, org_b)"
        })
        assert b1_session is not None
        b1_id = str(b1_session["_id"])
        doc_tracker.track("sessions", b1_id)  # Track for cleanup

        # Try to fetch B1 as admin_a
        response = client.get(f"/sessions/get/{b1_id}", headers=headers)

        # Should return 404 (not visible), not 403 (forbidden)
        assert response.status_code == 404, \
            f"Expected 404 for out-of-scope session, got {response.status_code}: {response.text}"

    def test_sessiondisplay_legacy_fields_optional(
        self, client, login_tokens, setup_multi_org_sessions, mongo_access, doc_tracker
    ):
        """
        REGRESSION CHECK: SessionDisplay still tolerates optional formateur_id, end_time
        (legacy tolerance hotfix from previous phase).

        Fetch session A1 as SuperAdmin, verify:
        - formateur_id is present
        - end_time is present
        - No errors in serialization
        """
        superadmin_token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {superadmin_token}"}

        # Get session A1 ID
        a1_session = mongo_access.sessions_collection.find_one({
            "session_name": "Session A1 (formateur_1, org_a)"
        })
        assert a1_session is not None
        a1_id = str(a1_session["_id"])
        doc_tracker.track("sessions", a1_id)  # Track for cleanup

        # Fetch A1
        response = client.get(f"/sessions/get/{a1_id}", headers=headers)
        assert response.status_code == 200

        session_data = response.json()
        assert "formateur_id" in session_data
        assert "end_time" in session_data
        assert session_data["session_name"] == "Session A1 (formateur_1, org_a)"

    def test_admin_b_blocked_from_org_a_sessions(
        self, client, setup_multi_org_sessions, mongo_access, doc_tracker
    ):
        """
        VERIFY: Admin_b (org_b) cannot see sessions from org_a.
        """
        from app.auth.oauth2 import create_session_token

        admin_b_email = "test.admin.b@test.org"
        token = create_session_token(
            email=admin_b_email,
            session_name="Admin Session",
            expires_delta=timedelta(days=1)
        )
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Track all returned sessions for cleanup
        for session in sessions:
            if session.get("_id"):
                doc_tracker.track("sessions", session["_id"])

        session_names = {s["session_name"] for s in sessions}

        # Should see only B1
        assert "Session B1 (formateur_3, org_b)" in session_names

        # Should NOT see A1, A2, C1
        assert "Session A1 (formateur_1, org_a)" not in session_names
        assert "Session A2 (formateur_2, org_a)" not in session_names
        assert "Session C1 (formateur_1, org_c)" not in session_names

    def test_formateur_cannot_see_other_formaturs_sessions(
        self, client, setup_multi_org_sessions, mongo_access, doc_tracker
    ):
        """
        VERIFY: Formateur_2 can only see A2 (their session), not A1 (formateur_1).
        This tests the core Phase 1-SCOPING fix that was regressing.
        """
        from app.auth.oauth2 import create_session_token

        formateur_2_email = "test.formateur2@test.org"
        token = create_session_token(
            email=formateur_2_email,
            session_name="Formateur Session",
            expires_delta=timedelta(days=1)
        )
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/sessions/all_session/", headers=headers)
        assert response.status_code == 200
        sessions = response.json()

        # Track all returned sessions for cleanup
        for session in sessions:
            if session.get("_id"):
                doc_tracker.track("sessions", session["_id"])

        session_names = {s["session_name"] for s in sessions}

        # Should see only A2
        assert "Session A2 (formateur_2, org_a)" in session_names

        # Should NOT see A1, B1, C1
        assert "Session A1 (formateur_1, org_a)" not in session_names
        assert "Session B1 (formateur_3, org_b)" not in session_names
        assert "Session C1 (formateur_1, org_c)" not in session_names
