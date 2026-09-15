"""
Image Access Control RBAC Tests
================================

Tests for ownership/scoping enforcement on DELETE /images/delete-image/{image_id} endpoint via check_resource_access():
- SuperAdmin bypasses access control (deletes any image)
- Owner deletes their own image (200)
- Admin deletes image from user in same organization (200)
- Admin deletes image from user in different organization (403)
- Formateur/Formé (non-owner, non-Admin) deletes image from another user (403)

Pattern: mirrors test_video_access_control.py and test_prompt_access_control.py structures with multi-org setup,
         but tests DELETE endpoint via check_resource_access() in ImageService.
"""

from datetime import datetime, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.core.security import hash_password
from fastApiProject.app.tests.conftest import ID_ORG_TEST


@pytest.fixture
def setup_multi_org_images(mongo_access, doc_tracker):
    """
    Create multi-org test data for image access control verification.

    Structure:
    - ORG_A (ID_ORG_TEST):
      - admin_a: Admin in ORG_A
      - formateur_a: Formateur in ORG_A
      - formé_a: Formé in ORG_A
      - Images: 3 images owned by different users in ORG_A

    - ORG_B (new org):
      - admin_b: Admin in ORG_B
      - formateur_b: Formateur in ORG_B
      - formé_b: Formé in ORG_B
      - Images: 2 images owned by different users in ORG_B

    - SuperAdmin: no org (organism_id=None)

    This tests that:
    - Admin_A cannot delete images from ORG_B
    - Admin_A can delete images owned by other users in ORG_A
    - SuperAdmin can delete all images from both orgs
    - Formateur_A cannot delete images from other users
    - Owner can always delete their own image
    """
    mongo = mongo_access
    created_docs = {
        "orgs": [],
        "users": [],
        "images": [],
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

        # 2. Create users for ORG_A
        admin_a_id = ObjectId()
        admin_a_email = "test.admin.a.image@test.org"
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
            "matricule": "IMAGE-ADMIN-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", admin_a_id)
        created_docs["users"].append({"email": admin_a_email, "id": admin_a_id})

        formateur_a_id = ObjectId()
        formateur_a_email = "test.formateur.a.image@test.org"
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
            "matricule": "IMAGE-FORM-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", formateur_a_id)
        created_docs["users"].append({"email": formateur_a_email, "id": formateur_a_id})

        forme_a_id = ObjectId()
        forme_a_email = "test.forme.a.image@test.org"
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
            "matricule": "IMAGE-STUD-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", forme_a_id)
        created_docs["users"].append({"email": forme_a_email, "id": forme_a_id})

        # 3. Create users for ORG_B
        admin_b_id = ObjectId()
        admin_b_email = "test.admin.b.image@test.org"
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
            "matricule": "IMAGE-ADMIN-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", admin_b_id)
        created_docs["users"].append({"email": admin_b_email, "id": admin_b_id})

        formateur_b_id = ObjectId()
        formateur_b_email = "test.formateur.b.image@test.org"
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
            "matricule": "IMAGE-FORM-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", formateur_b_id)
        created_docs["users"].append({"email": formateur_b_email, "id": formateur_b_id})

        forme_b_id = ObjectId()
        forme_b_email = "test.forme.b.image@test.org"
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
            "matricule": "IMAGE-STUD-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", forme_b_id)
        created_docs["users"].append({"email": forme_b_email, "id": forme_b_id})

        # 4. Create images for ORG_A (3 images from 3 different users)
        image_a1 = {
            "_id": ObjectId(),
            "prompt": "A futuristic cityscape",
            "image_url": "https://example.com/image_a1.png",
            "user_email": admin_a_email,
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }
        image_a2 = {
            "_id": ObjectId(),
            "prompt": "A serene mountain landscape",
            "image_url": "https://example.com/image_a2.png",
            "user_email": formateur_a_email,
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }
        image_a3 = {
            "_id": ObjectId(),
            "prompt": "An abstract art piece",
            "image_url": "https://example.com/image_a3.png",
            "user_email": forme_a_email,
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }

        mongo.image_collection.insert_many([image_a1, image_a2, image_a3])
        doc_tracker.track("image", image_a1["_id"])
        doc_tracker.track("image", image_a2["_id"])
        doc_tracker.track("image", image_a3["_id"])
        created_docs["images"].extend([image_a1, image_a2, image_a3])

        # 5. Create images for ORG_B (2 images from 2 different users)
        image_b1 = {
            "_id": ObjectId(),
            "prompt": "A tropical beach sunset",
            "image_url": "https://example.com/image_b1.png",
            "user_email": admin_b_email,
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }
        image_b2 = {
            "_id": ObjectId(),
            "prompt": "A magical forest",
            "image_url": "https://example.com/image_b2.png",
            "user_email": formateur_b_email,
            "cost": 0.02,
            "tokens_in": 5,
            "modelused": "dall-e-3",
            "type": "image",
            "created_at": datetime.now(timezone.utc)
        }

        mongo.image_collection.insert_many([image_b1, image_b2])
        doc_tracker.track("image", image_b1["_id"])
        doc_tracker.track("image", image_b2["_id"])
        created_docs["images"].extend([image_b1, image_b2])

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
            "images": {
                "a1": {"id": str(image_a1["_id"]), "owner": admin_a_email},
                "a2": {"id": str(image_a2["_id"]), "owner": formateur_a_email},
                "a3": {"id": str(image_a3["_id"]), "owner": forme_a_email},
                "b1": {"id": str(image_b1["_id"]), "owner": admin_b_email},
                "b2": {"id": str(image_b2["_id"]), "owner": formateur_b_email},
            }
        }

    except Exception as e:
        import sys
        print(f"Error in setup_multi_org_images: {e}", file=sys.stderr)
        raise


@pytest.mark.images
class TestImageAccessControl:
    """
    Comprehensive tests for image access control via check_resource_access() on DELETE.
    Verifies SuperAdmin/Admin/Formateur/Formé behavior on DELETE /images/delete-image/{image_id}.
    """

    def test_owner_deletes_own_image_200(
        self, client, login_tokens, setup_multi_org_images, mongo_access, doc_tracker
    ):
        """
        SCENARIO 1: Owner deletes their own image → 200 OK.

        Expected: Admin_A calls DELETE /images/delete-image/{image_a1_id} (his own image)
                  Should return 200 and image should be deleted from DB
        """
        admin_a_email = setup_multi_org_images["users"]["admin_a"]["email"]
        image_a1_id = setup_multi_org_images["images"]["a1"]["id"]

        # Login as admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A calls DELETE /images/delete-image/{image_a1_id} (his own image)
        response = client.delete(f"/images/delete-image/{image_a1_id}", headers=headers)
        assert response.status_code == 200, (
            f"DELETE /images/delete-image/{image_a1_id} failed: {response.text}"
        )

        result = response.json()
        assert result.get("deleted_count") == 1, (
            f"Expected deleted_count=1, got {result.get('deleted_count')}: {result}"
        )

        # Verify image is gone from DB
        image = mongo_access.image_collection.find_one({"_id": ObjectId(image_a1_id)})
        assert image is None, f"Image should be deleted but still exists in DB: {image}"

        print(f"[OK] Owner (Admin_A) deletes own image {image_a1_id} → 200")

    def test_admin_deletes_image_from_same_org_200(
        self, client, login_tokens, setup_multi_org_images, mongo_access, doc_tracker
    ):
        """
        SCENARIO 2: Admin deletes image from user in SAME organization → 200 OK.

        Expected: Admin_A calls DELETE /images/delete-image/{image_a2_id} (owned by Formateur_A, same org)
                  Should return 200 and image should be deleted from DB
        """
        admin_a_email = setup_multi_org_images["users"]["admin_a"]["email"]
        image_a2_id = setup_multi_org_images["images"]["a2"]["id"]

        # Login as admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A calls DELETE /images/delete-image/{image_a2_id} (owned by Formateur_A, same org)
        response = client.delete(f"/images/delete-image/{image_a2_id}", headers=headers)
        assert response.status_code == 200, (
            f"Admin should delete image from same org, got {response.status_code}: {response.text}"
        )

        result = response.json()
        assert result.get("deleted_count") == 1, (
            f"Expected deleted_count=1, got {result.get('deleted_count')}: {result}"
        )

        # Verify image is gone from DB
        image = mongo_access.image_collection.find_one({"_id": ObjectId(image_a2_id)})
        assert image is None, f"Image should be deleted but still exists in DB: {image}"

        print("[OK] Admin (Admin_A) deletes image from same-org user (Formateur_A) → 200")

    def test_admin_deletes_image_from_different_org_403(
        self, client, login_tokens, setup_multi_org_images, mongo_access, doc_tracker
    ):
        """
        SCENARIO 3: Admin deletes image from user in DIFFERENT organization → 403 Forbidden.

        Expected: Admin_A calls DELETE /images/delete-image/{image_b1_id} (owned by Admin_B, different org)
                  Should return 403 Forbidden
        """
        admin_a_email = setup_multi_org_images["users"]["admin_a"]["email"]
        image_b1_id = setup_multi_org_images["images"]["b1"]["id"]

        # Login as admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A tries to delete image_b1 (from different org)
        response = client.delete(f"/images/delete-image/{image_b1_id}", headers=headers)
        assert response.status_code == 403, (
            f"Admin_A should get 403 for image from different org, got {response.status_code}: {response.text}"
        )

        error_detail = response.json().get("detail", "")
        assert "not authorized" in error_detail.lower(), (
            f"Expected 'not authorized' in error message, got: {error_detail}"
        )

        # Verify image still exists in DB (not deleted)
        image = mongo_access.image_collection.find_one({"_id": ObjectId(image_b1_id)})
        assert image is not None, "Image should NOT be deleted since delete was forbidden"

        print("[OK] Admin (Admin_A) tries to delete image from different-org user → 403")

    def test_formateur_deletes_other_user_image_403(
        self, client, login_tokens, setup_multi_org_images, mongo_access, doc_tracker
    ):
        """
        SCENARIO 4: Formateur/Formé (non-owner, non-Admin) deletes image from another user → 403 Forbidden.

        Expected: Formateur_A calls DELETE /images/delete-image/{image_a1_id} (owned by Admin_A, same org but not owner)
                  Should return 403 Forbidden
        """
        formateur_a_email = setup_multi_org_images["users"]["formateur_a"]["email"]
        image_a1_id = setup_multi_org_images["images"]["a1"]["id"]

        # Login as formateur_a
        response = client.post(
            "/auth/token",
            data={"username": formateur_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.text}"
        formateur_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {formateur_a_token}"}

        # Formateur_A tries to delete image_a1 (owned by Admin_A, same org but not owner)
        response = client.delete(f"/images/delete-image/{image_a1_id}", headers=headers)
        assert response.status_code == 403, (
            f"Formateur should get 403 for non-owned image, got {response.status_code}: {response.text}"
        )

        error_detail = response.json().get("detail", "")
        assert "not authorized" in error_detail.lower(), (
            f"Expected 'not authorized' in error message, got: {error_detail}"
        )

        # Verify image still exists in DB (not deleted)
        image = mongo_access.image_collection.find_one({"_id": ObjectId(image_a1_id)})
        assert image is not None, "Image should NOT be deleted since delete was forbidden"

        print("[OK] Formateur (Formateur_A) tries to delete image from other user → 403")

    def test_superadmin_deletes_any_image_200(
        self, client, login_tokens, setup_multi_org_images, mongo_access, doc_tracker
    ):
        """
        BONUS: SuperAdmin bypasses access control and deletes any image → 200 OK.

        Expected: SuperAdmin calls DELETE /images/delete-image/{image_b1_id} (from different org)
                  Should return 200 and image should be deleted from DB (access control bypassed)
        """
        superadmin_token = login_tokens.get("superadmin")
        assert superadmin_token, "SuperAdmin token not found in login_tokens"
        headers = {"Authorization": f"Bearer {superadmin_token}"}

        # SuperAdmin deletes image_b1 (from org_b)
        image_b1_id = setup_multi_org_images["images"]["b1"]["id"]
        response = client.delete(f"/images/delete-image/{image_b1_id}", headers=headers)
        assert response.status_code == 200, (
            f"SuperAdmin should delete any image, got {response.status_code}: {response.text}"
        )

        result = response.json()
        assert result.get("deleted_count") == 1, (
            f"Expected deleted_count=1, got {result.get('deleted_count')}: {result}"
        )

        # Verify image is gone from DB
        image = mongo_access.image_collection.find_one({"_id": ObjectId(image_b1_id)})
        assert image is None, f"Image should be deleted but still exists in DB: {image}"

        print("[OK] SuperAdmin deletes image from different org → 200 (bypass)")
