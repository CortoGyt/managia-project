"""
Video Access Control RBAC Tests
================================

Tests for ownership/scoping enforcement on GET /videos/ endpoint:
- SuperAdmin sees all videos across all organizations
- Admin sees only videos from their organization
- Formateur/Formé see only their own videos (parameter ignored)

Pattern: mirrors test_session_visibility_scoping.py structure with multi-org setup.
"""

from datetime import datetime, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.core.security import hash_password
from fastApiProject.app.tests.conftest import ID_ORG_TEST


@pytest.fixture
def setup_multi_org_videos(mongo_access, doc_tracker):
    """
    Create multi-org test data for video access control verification.

    Structure:
    - ORG_A (ID_ORG_TEST):
      - admin_a: user in ORG_A
      - formateur_a: user in ORG_A
      - formé_a: user in ORG_A
      - Videos: 3 videos owned by different users in ORG_A

    - ORG_B (new org):
      - admin_b: user in ORG_B
      - formateur_b: user in ORG_B
      - formé_b: user in ORG_B
      - Videos: 2 videos owned by different users in ORG_B

    - SuperAdmin: no org (organism_id=None)

    This tests that:
    - Admin_A cannot see videos from ORG_B
    - SuperAdmin sees all videos from both orgs
    - Formateur_A ignores user_email parameter
    - Formé_A ignores user_email parameter
    """
    mongo = mongo_access
    created_docs = {
        "orgs": [],
        "users": [],
        "videos": [],
    }

    try:
        # 1. Create second organization (ORG_B)
        org_b_id = ObjectId()
        mongo.organismes_collection.insert_one({
            "_id": org_b_id,
            "nom": "Test Organization B",
            "adresse": "2 Test Street B",
            "ville": "Test City B",
            "code_postal": "00001",
            "contact": "testb@test.org",
            "org_code": "TESTORG_B",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("organismes", org_b_id)
        created_docs["orgs"].append(org_b_id)

        # 2. Create users for ORG_A (use existing admin/formateur fixtures or create new)
        admin_a_id = ObjectId()
        admin_a_email = "test.admin.a@test.org"
        mongo.users_collection.insert_one({
            "_id": admin_a_id,
            "email": admin_a_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "AdminA",
            "roles": ["Admin"],
            "organism_id": ID_ORG_TEST,
            "matricule": "VIDEO-ADMIN-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", admin_a_id)
        created_docs["users"].append({"email": admin_a_email, "id": admin_a_id})

        formateur_a_id = ObjectId()
        formateur_a_email = "test.formateur.a.video@test.org"
        mongo.users_collection.insert_one({
            "_id": formateur_a_id,
            "email": formateur_a_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FmtA",
            "roles": ["Formateur"],
            "organism_id": ID_ORG_TEST,
            "matricule": "VIDEO-FORM-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", formateur_a_id)
        created_docs["users"].append({"email": formateur_a_email, "id": formateur_a_id})

        forme_a_id = ObjectId()
        forme_a_email = "test.forme.a.video@test.org"
        mongo.users_collection.insert_one({
            "_id": forme_a_id,
            "email": forme_a_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FormeA",
            "roles": ["Formé"],
            "organism_id": ID_ORG_TEST,
            "matricule": "VIDEO-STUD-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", forme_a_id)
        created_docs["users"].append({"email": forme_a_email, "id": forme_a_id})

        # 3. Create users for ORG_B
        admin_b_id = ObjectId()
        admin_b_email = "test.admin.b.video@test.org"
        mongo.users_collection.insert_one({
            "_id": admin_b_id,
            "email": admin_b_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "AdminB",
            "roles": ["Admin"],
            "organism_id": org_b_id,
            "matricule": "VIDEO-ADMIN-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", admin_b_id)
        created_docs["users"].append({"email": admin_b_email, "id": admin_b_id})

        formateur_b_id = ObjectId()
        formateur_b_email = "test.formateur.b.video@test.org"
        mongo.users_collection.insert_one({
            "_id": formateur_b_id,
            "email": formateur_b_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FmtB",
            "roles": ["Formateur"],
            "organism_id": org_b_id,
            "matricule": "VIDEO-FORM-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", formateur_b_id)
        created_docs["users"].append({"email": formateur_b_email, "id": formateur_b_id})

        forme_b_id = ObjectId()
        forme_b_email = "test.forme.b.video@test.org"
        mongo.users_collection.insert_one({
            "_id": forme_b_id,
            "email": forme_b_email,
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "nom": "Test",
            "prenom": "FormeB",
            "roles": ["Formé"],
            "organism_id": org_b_id,
            "matricule": "VIDEO-STUD-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", forme_b_id)
        created_docs["users"].append({"email": forme_b_email, "id": forme_b_id})

        # 4. Create videos for ORG_A (3 videos from 3 different users)
        video_a1 = {
            "_id": ObjectId(),
            "user_email": admin_a_email,
            "prompt": "Video A1 owned by Admin A",
            "video_url": "https://example.com/a1.mp4",
            "public_id": "a1_public",
            "cost": 0.50,
            "tokens_in": 10,
            "modelused": "amazon-nova-reel-1-0",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }
        video_a2 = {
            "_id": ObjectId(),
            "user_email": formateur_a_email,
            "prompt": "Video A2 owned by Formateur A",
            "video_url": "https://example.com/a2.mp4",
            "public_id": "a2_public",
            "cost": 0.50,
            "tokens_in": 10,
            "modelused": "amazon-nova-reel-1-0",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }
        video_a3 = {
            "_id": ObjectId(),
            "user_email": forme_a_email,
            "prompt": "Video A3 owned by Formé A",
            "video_url": "https://example.com/a3.mp4",
            "public_id": "a3_public",
            "cost": 0.50,
            "tokens_in": 10,
            "modelused": "amazon-nova-reel-1-0",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }

        mongo.video_collection.insert_many([video_a1, video_a2, video_a3])
        doc_tracker.track("video", video_a1["_id"])
        doc_tracker.track("video", video_a2["_id"])
        doc_tracker.track("video", video_a3["_id"])
        created_docs["videos"].extend([video_a1, video_a2, video_a3])

        # 5. Create videos for ORG_B (2 videos from 2 different users)
        video_b1 = {
            "_id": ObjectId(),
            "user_email": admin_b_email,
            "prompt": "Video B1 owned by Admin B",
            "video_url": "https://example.com/b1.mp4",
            "public_id": "b1_public",
            "cost": 0.50,
            "tokens_in": 10,
            "modelused": "amazon-nova-reel-1-0",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }
        video_b2 = {
            "_id": ObjectId(),
            "user_email": formateur_b_email,
            "prompt": "Video B2 owned by Formateur B",
            "video_url": "https://example.com/b2.mp4",
            "public_id": "b2_public",
            "cost": 0.50,
            "tokens_in": 10,
            "modelused": "amazon-nova-reel-1-0",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }

        mongo.video_collection.insert_many([video_b1, video_b2])
        doc_tracker.track("video", video_b1["_id"])
        doc_tracker.track("video", video_b2["_id"])
        created_docs["videos"].extend([video_b1, video_b2])

        yield {
            "orgs": {
                "org_a": str(ID_ORG_TEST),
                "org_b": str(org_b_id),
            },
            "users": {
                "admin_a": {"id": str(admin_a_id), "email": admin_a_email},
                "formateur_a": {"id": str(formateur_a_id), "email": formateur_a_email},
                "forme_a": {"id": str(forme_a_id), "email": forme_a_email},
                "admin_b": {"id": str(admin_b_id), "email": admin_b_email},
                "formateur_b": {"id": str(formateur_b_id), "email": formateur_b_email},
                "forme_b": {"id": str(forme_b_id), "email": forme_b_email},
            },
            "videos": {
                "a1": {"id": str(video_a1["_id"]), "owner": admin_a_email},
                "a2": {"id": str(video_a2["_id"]), "owner": formateur_a_email},
                "a3": {"id": str(video_a3["_id"]), "owner": forme_a_email},
                "b1": {"id": str(video_b1["_id"]), "owner": admin_b_email},
                "b2": {"id": str(video_b2["_id"]), "owner": formateur_b_email},
            }
        }

    except Exception as e:
        import sys
        print(f"Error in setup_multi_org_videos: {e}", file=sys.stderr)
        raise


@pytest.mark.videos
class TestVideoAccessControl:
    """
    Comprehensive tests for video access control (ownership/scoping).
    Verifies SuperAdmin/Admin/Formateur/Formé behavior on GET /videos/.
    """

    def test_admin_without_user_email_sees_own_org_videos(
        self, client, login_tokens, setup_multi_org_videos, mongo_access, doc_tracker
    ):
        """
        SCENARIO 1: Admin SANS user_email → voit les vidéos de TOUS les users de son org.

        Expected: Admin_A calls GET /videos/ (no user_email param)
                  Should return 3 videos (a1, a2, a3) from ORG_A
                  Should NOT return videos from ORG_B
        """
        # Need to login as admin_a (create token manually since not in standard fixtures)
        admin_a_email = setup_multi_org_videos["users"]["admin_a"]["email"]
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A calls GET /videos/ without user_email parameter
        response = client.get("/videos/", headers=headers)
        assert response.status_code == 200, f"GET /videos/ failed: {response.text}"

        videos = response.json()
        assert isinstance(videos, list), f"Expected list, got {type(videos)}"

        # Extract owner emails from returned videos
        owner_emails = {v.get("user_email") for v in videos}

        # VERIFY: Should see videos from all ORG_A users (admin_a, formateur_a, forme_a)
        org_a_users = {
            setup_multi_org_videos["users"]["admin_a"]["email"],
            setup_multi_org_videos["users"]["formateur_a"]["email"],
            setup_multi_org_videos["users"]["forme_a"]["email"],
        }
        org_b_users = {
            setup_multi_org_videos["users"]["admin_b"]["email"],
            setup_multi_org_videos["users"]["formateur_b"]["email"],
        }

        # All ORG_A videos should be present
        for org_a_email in org_a_users:
            assert org_a_email in owner_emails, (
                f"Admin_A should see video from {org_a_email} (same org), "
                f"but got owner_emails={owner_emails}"
            )

        # No ORG_B videos should be present
        for org_b_email in org_b_users:
            assert org_b_email not in owner_emails, (
                f"Admin_A should NOT see video from {org_b_email} (different org), "
                f"but it's in owner_emails={owner_emails}"
            )

        print(f"[OK] Admin without user_email sees {len(videos)} videos (all from own org)")

    def test_admin_with_other_org_user_email_gets_403(
        self, client, login_tokens, setup_multi_org_videos, mongo_access, doc_tracker
    ):
        """
        SCENARIO 2: Admin AVEC user_email d'un user d'une AUTRE org → 403.

        Expected: Admin_A calls GET /videos?user_email=admin_b@org_b (different org)
                  Should return 403 Forbidden
        """
        admin_a_email = setup_multi_org_videos["users"]["admin_a"]["email"]
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A tries to access videos of admin_b (different org)
        admin_b_email = setup_multi_org_videos["users"]["admin_b"]["email"]
        response = client.get(f"/videos/?user_email={admin_b_email}", headers=headers)

        # Should be 403 Forbidden
        assert response.status_code == 403, (
            f"Expected 403, got {response.status_code}: {response.text}"
        )
        error_detail = response.json().get("detail", "")
        assert "Not authorized" in error_detail or "not authorized" in error_detail.lower(), (
            f"Expected 'Not authorized' in error message, got: {error_detail}"
        )

        print("[OK] Admin_A gets 403 when trying to access videos of user from other org")

    def test_superadmin_without_user_email_sees_all_videos(
        self, client, login_tokens, setup_multi_org_videos, mongo_access, doc_tracker
    ):
        """
        SCENARIO 3: SuperAdmin SANS user_email → voit les vidéos de TOUTES les orgs.

        Expected: SuperAdmin calls GET /videos/ (no user_email param)
                  Should return 5 videos total (3 from ORG_A + 2 from ORG_B)
        """
        superadmin_token = login_tokens.get("superadmin")
        assert superadmin_token, "SuperAdmin token not found in login_tokens"
        headers = {"Authorization": f"Bearer {superadmin_token}"}

        # SuperAdmin calls GET /videos/ without user_email parameter
        response = client.get("/videos/", headers=headers)
        assert response.status_code == 200, f"GET /videos/ failed: {response.text}"

        videos = response.json()
        assert isinstance(videos, list), f"Expected list, got {type(videos)}"

        # VERIFY: Should see all 5 videos (from both orgs)
        owner_emails = {v.get("user_email") for v in videos}

        all_expected_emails = {
            setup_multi_org_videos["users"]["admin_a"]["email"],
            setup_multi_org_videos["users"]["formateur_a"]["email"],
            setup_multi_org_videos["users"]["forme_a"]["email"],
            setup_multi_org_videos["users"]["admin_b"]["email"],
            setup_multi_org_videos["users"]["formateur_b"]["email"],
        }

        # Filter to only our test videos
        test_videos = [v for v in videos if v.get("user_email") in all_expected_emails]
        assert len(test_videos) == 5, (
            f"SuperAdmin should see all 5 test videos, but got {len(test_videos)}: "
            f"owner_emails={owner_emails}"
        )

        print(f"[OK] SuperAdmin sees all {len(test_videos)} videos from all orgs")

    def test_formateur_ignores_user_email_parameter(
        self, client, login_tokens, setup_multi_org_videos, mongo_access, doc_tracker
    ):
        """
        SCENARIO 4: Formateur/Formé AVEC user_email → le paramètre est ignoré,
                   seules ses propres vidéos retournées.

        Expected: Formateur_A calls GET /videos?user_email=admin_a@... (tries to get admin's videos)
                  Should return only his own video (a2), NOT admin_a's video (a1)
                  No error, just forced scoping to his own email
        """
        formateur_a_email = setup_multi_org_videos["users"]["formateur_a"]["email"]
        response = client.post(
            "/auth/token",
            data={"username": formateur_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200
        formateur_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {formateur_a_token}"}

        # Formateur_A tries to pass user_email=admin_a, which should be ignored
        admin_a_email = setup_multi_org_videos["users"]["admin_a"]["email"]
        response = client.get(f"/videos/?user_email={admin_a_email}", headers=headers)

        assert response.status_code == 200, (
            f"Formateur should get 200 (parameter ignored), got {response.status_code}: {response.text}"
        )

        videos = response.json()
        assert isinstance(videos, list), f"Expected list, got {type(videos)}"

        # VERIFY: Should ONLY see his own video (a2), NOT admin_a's (a1)
        returned_emails = {v.get("user_email") for v in videos}

        # Filter to our test videos
        test_video_emails = {
            setup_multi_org_videos["users"]["admin_a"]["email"],
            setup_multi_org_videos["users"]["formateur_a"]["email"],
            setup_multi_org_videos["users"]["forme_a"]["email"],
        }

        assert admin_a_email not in returned_emails or len(videos) == 0 or all(
            v.get("user_email") == formateur_a_email for v in videos if v.get("user_email") in test_video_emails
        ), (
            f"Formateur_A should NOT see admin_a's videos even when requested. "
            f"Returned emails: {returned_emails}"
        )

        # Verify his own videos are present
        own_videos = [v for v in videos if v.get("user_email") == formateur_a_email]
        assert len(own_videos) > 0, (
            f"Formateur_A should see at least 1 of his own videos, "
            f"but got videos from: {returned_emails}"
        )

        print(f"[OK] Formateur_A sees only own videos ({len(own_videos)}), user_email param ignored")
