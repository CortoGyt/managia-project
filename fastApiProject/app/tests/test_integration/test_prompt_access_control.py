"""
Prompt Access Control RBAC Tests
==================================

Tests for ownership/scoping enforcement on GET /prompts/get/{id} endpoint via check_resource_access():
- SuperAdmin bypasses access control (accesses any prompt)
- Owner accesses their own prompt (200)
- Admin accesses prompt from user in same organization (200)
- Admin accesses prompt from user in different organization (403)
- Formateur/Formé (non-owner, non-Admin) accesses prompt from another user (403)

Pattern: mirrors test_video_access_control.py structure with multi-org setup,
         but tests individual resource access via check_resource_access() in ServiceBase.
"""

from datetime import datetime, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.core.security import hash_password
from fastApiProject.app.tests.conftest import ID_ORG_TEST


@pytest.fixture
def setup_multi_org_prompts(mongo_access, doc_tracker):
    """
    Create multi-org test data for prompt access control verification.

    Structure:
    - ORG_A (ID_ORG_TEST):
      - admin_a: Admin in ORG_A
      - formateur_a: Formateur in ORG_A
      - formé_a: Formé in ORG_A
      - Prompts: 3 prompts owned by different users in ORG_A

    - ORG_B (new org):
      - admin_b: Admin in ORG_B
      - formateur_b: Formateur in ORG_B
      - formé_b: Formé in ORG_B
      - Prompts: 2 prompts owned by different users in ORG_B

    - SuperAdmin: no org (organism_id=None)

    This tests that:
    - Admin_A cannot access prompts from ORG_B
    - Admin_A can access prompts owned by other users in ORG_A
    - SuperAdmin can access all prompts from both orgs
    - Formateur_A cannot access prompts from other users
    - Owner can always access their own prompt
    """
    mongo = mongo_access
    created_docs = {
        "orgs": [],
        "users": [],
        "prompts": [],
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
        admin_a_email = "test.admin.a.prompt@test.org"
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
            "matricule": "PROMPT-ADMIN-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", admin_a_id)
        created_docs["users"].append({"email": admin_a_email, "id": admin_a_id})

        formateur_a_id = ObjectId()
        formateur_a_email = "test.formateur.a.prompt@test.org"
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
            "matricule": "PROMPT-FORM-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", formateur_a_id)
        created_docs["users"].append({"email": formateur_a_email, "id": formateur_a_id})

        forme_a_id = ObjectId()
        forme_a_email = "test.forme.a.prompt@test.org"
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
            "matricule": "PROMPT-STUD-A-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", forme_a_id)
        created_docs["users"].append({"email": forme_a_email, "id": forme_a_id})

        # 3. Create users for ORG_B
        admin_b_id = ObjectId()
        admin_b_email = "test.admin.b.prompt@test.org"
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
            "matricule": "PROMPT-ADMIN-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", admin_b_id)
        created_docs["users"].append({"email": admin_b_email, "id": admin_b_id})

        formateur_b_id = ObjectId()
        formateur_b_email = "test.formateur.b.prompt@test.org"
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
            "matricule": "PROMPT-FORM-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", formateur_b_id)
        created_docs["users"].append({"email": formateur_b_email, "id": formateur_b_id})

        forme_b_id = ObjectId()
        forme_b_email = "test.forme.b.prompt@test.org"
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
            "matricule": "PROMPT-STUD-B-001",
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("users", forme_b_id)
        created_docs["users"].append({"email": forme_b_email, "id": forme_b_id})

        # 4. Create prompts for ORG_A (3 prompts from 3 different users)
        # Prompt A1: owned by Admin_A
        prompt_a1 = {
            "_id": ObjectId(),
            "user_email": admin_a_email,
            "user_prompt": "Explain quantum computing",
            "generated_response": "Quantum computing uses quantum bits...",
            "modelused": "gpt-4",
            "page": "ai-tools",
            "type": "text",
            "image_name": None,
            "cost": 0.05,
            "tokens_in": 20,
            "tokens_out": 150,
            "total_tokens": 170,
            "created_at": datetime.now(timezone.utc)
        }

        # Prompt A2: owned by Formateur_A
        prompt_a2 = {
            "_id": ObjectId(),
            "user_email": formateur_a_email,
            "user_prompt": "What is machine learning?",
            "generated_response": "Machine learning is a subset of AI...",
            "modelused": "gpt-4",
            "page": "ai-tools",
            "type": "text",
            "image_name": None,
            "cost": 0.05,
            "tokens_in": 18,
            "tokens_out": 140,
            "total_tokens": 158,
            "created_at": datetime.now(timezone.utc)
        }

        # Prompt A3: owned by Formé_A
        prompt_a3 = {
            "_id": ObjectId(),
            "user_email": forme_a_email,
            "user_prompt": "Explain neural networks",
            "generated_response": "Neural networks are inspired by the brain...",
            "modelused": "gpt-4",
            "page": "ai-tools",
            "type": "text",
            "image_name": None,
            "cost": 0.05,
            "tokens_in": 16,
            "tokens_out": 130,
            "total_tokens": 146,
            "created_at": datetime.now(timezone.utc)
        }

        mongo.prompt_collection.insert_many([prompt_a1, prompt_a2, prompt_a3])
        doc_tracker.track("prompt", prompt_a1["_id"])
        doc_tracker.track("prompt", prompt_a2["_id"])
        doc_tracker.track("prompt", prompt_a3["_id"])
        created_docs["prompts"].extend([prompt_a1, prompt_a2, prompt_a3])

        # 5. Create prompts for ORG_B (2 prompts from 2 different users)
        # Prompt B1: owned by Admin_B
        prompt_b1 = {
            "_id": ObjectId(),
            "user_email": admin_b_email,
            "user_prompt": "How does blockchain work?",
            "generated_response": "Blockchain is a distributed ledger...",
            "modelused": "gpt-4",
            "page": "tech-concepts",
            "type": "text",
            "image_name": None,
            "cost": 0.06,
            "tokens_in": 22,
            "tokens_out": 160,
            "total_tokens": 182,
            "created_at": datetime.now(timezone.utc)
        }

        # Prompt B2: owned by Formateur_B
        prompt_b2 = {
            "_id": ObjectId(),
            "user_email": formateur_b_email,
            "user_prompt": "Explain cloud computing",
            "generated_response": "Cloud computing provides on-demand computing...",
            "modelused": "gpt-4",
            "page": "tech-concepts",
            "type": "text",
            "image_name": None,
            "cost": 0.06,
            "tokens_in": 21,
            "tokens_out": 155,
            "total_tokens": 176,
            "created_at": datetime.now(timezone.utc)
        }

        mongo.prompt_collection.insert_many([prompt_b1, prompt_b2])
        doc_tracker.track("prompt", prompt_b1["_id"])
        doc_tracker.track("prompt", prompt_b2["_id"])
        created_docs["prompts"].extend([prompt_b1, prompt_b2])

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
            "prompts": {
                "a1": {"id": str(prompt_a1["_id"]), "owner": admin_a_email},
                "a2": {"id": str(prompt_a2["_id"]), "owner": formateur_a_email},
                "a3": {"id": str(prompt_a3["_id"]), "owner": forme_a_email},
                "b1": {"id": str(prompt_b1["_id"]), "owner": admin_b_email},
                "b2": {"id": str(prompt_b2["_id"]), "owner": formateur_b_email},
            }
        }

    except Exception as e:
        import sys
        print(f"Error in setup_multi_org_prompts: {e}", file=sys.stderr)
        raise


@pytest.mark.prompts
class TestPromptAccessControl:
    """
    Comprehensive tests for prompt access control via check_resource_access().
    Verifies SuperAdmin/Admin/Formateur/Formé behavior on GET /prompts/get/{id}.
    """

    def test_owner_accesses_own_prompt_200(
        self, client, login_tokens, setup_multi_org_prompts, mongo_access, doc_tracker
    ):
        """
        SCENARIO 1: Owner accesses their own prompt → 200 OK.

        Expected: Admin_A calls GET /prompts/get/{prompt_a1_id} (his own prompt)
                  Should return 200 and the prompt
        """
        admin_a_email = setup_multi_org_prompts["users"]["admin_a"]["email"]
        prompt_a1_id = setup_multi_org_prompts["prompts"]["a1"]["id"]

        # Login as admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A calls GET /prompts/get/{prompt_a1_id} (his own prompt)
        response = client.get(f"/prompts/get/{prompt_a1_id}", headers=headers)
        assert response.status_code == 200, f"GET /prompts/get/{prompt_a1_id} failed: {response.text}"

        prompt = response.json()
        assert prompt["id"] == prompt_a1_id, f"Expected prompt {prompt_a1_id}, got {prompt['id']}"
        assert prompt["user_email"] == admin_a_email, f"Expected owner {admin_a_email}, got {prompt['user_email']}"

        print(f"[OK] Owner (Admin_A) accesses own prompt {prompt_a1_id} → 200")

    def test_admin_accesses_prompt_from_same_org_200(
        self, client, login_tokens, setup_multi_org_prompts, mongo_access, doc_tracker
    ):
        """
        SCENARIO 2: Admin accesses prompt from user in SAME organization → 200 OK.

        Expected: Admin_A calls GET /prompts/get/{prompt_a2_id} (owned by Formateur_A, same org)
                  Should return 200 and the prompt
        """
        admin_a_email = setup_multi_org_prompts["users"]["admin_a"]["email"]
        formateur_a_email = setup_multi_org_prompts["users"]["formateur_a"]["email"]
        prompt_a2_id = setup_multi_org_prompts["prompts"]["a2"]["id"]

        # Login as admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A calls GET /prompts/get/{prompt_a2_id} (owned by Formateur_A, same org)
        response = client.get(f"/prompts/get/{prompt_a2_id}", headers=headers)
        assert response.status_code == 200, (
            f"Admin should access prompt from same org, got {response.status_code}: {response.text}"
        )

        prompt = response.json()
        assert prompt["id"] == prompt_a2_id, f"Expected prompt {prompt_a2_id}, got {prompt['id']}"
        assert prompt["user_email"] == formateur_a_email, (
            f"Expected owner {formateur_a_email}, got {prompt['user_email']}"
        )

        print("[OK] Admin (Admin_A) accesses prompt from same-org user (Formateur_A) → 200")

    def test_admin_accesses_prompt_from_different_org_403(
        self, client, login_tokens, setup_multi_org_prompts, mongo_access, doc_tracker
    ):
        """
        SCENARIO 3: Admin accesses prompt from user in DIFFERENT organization → 403 Forbidden.

        Expected: Admin_A calls GET /prompts/get/{prompt_b1_id} (owned by Admin_B, different org)
                  Should return 403 Forbidden
        """
        admin_a_email = setup_multi_org_prompts["users"]["admin_a"]["email"]
        prompt_b1_id = setup_multi_org_prompts["prompts"]["b1"]["id"]

        # Login as admin_a
        response = client.post(
            "/auth/token",
            data={"username": admin_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.text}"
        admin_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_a_token}"}

        # Admin_A tries to access prompt_b1 (from different org)
        response = client.get(f"/prompts/get/{prompt_b1_id}", headers=headers)
        assert response.status_code == 403, (
            f"Admin_A should get 403 for prompt from different org, got {response.status_code}: {response.text}"
        )

        error_detail = response.json().get("detail", "")
        assert "not authorized" in error_detail.lower(), (
            f"Expected 'not authorized' in error message, got: {error_detail}"
        )

        print("[OK] Admin (Admin_A) tries to access prompt from different-org user → 403")

    def test_formateur_accesses_other_user_prompt_403(
        self, client, login_tokens, setup_multi_org_prompts, mongo_access, doc_tracker
    ):
        """
        SCENARIO 4: Formateur/Formé (non-owner, non-Admin) accesses prompt from another user → 403 Forbidden.

        Expected: Formateur_A calls GET /prompts/get/{prompt_a1_id} (owned by Admin_A, same org but not owner)
                  Should return 403 Forbidden
        """
        formateur_a_email = setup_multi_org_prompts["users"]["formateur_a"]["email"]
        prompt_a1_id = setup_multi_org_prompts["prompts"]["a1"]["id"]

        # Login as formateur_a
        response = client.post(
            "/auth/token",
            data={"username": formateur_a_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert response.status_code == 200, f"Login failed: {response.text}"
        formateur_a_token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {formateur_a_token}"}

        # Formateur_A tries to access prompt_a1 (owned by Admin_A, same org but not owner)
        response = client.get(f"/prompts/get/{prompt_a1_id}", headers=headers)
        assert response.status_code == 403, (
            f"Formateur should get 403 for non-owned prompt, got {response.status_code}: {response.text}"
        )

        error_detail = response.json().get("detail", "")
        assert "not authorized" in error_detail.lower(), (
            f"Expected 'not authorized' in error message, got: {error_detail}"
        )

        print("[OK] Formateur (Formateur_A) tries to access prompt from other user → 403")

    def test_superadmin_accesses_any_prompt_200(
        self, client, login_tokens, setup_multi_org_prompts, mongo_access, doc_tracker
    ):
        """
        BONUS: SuperAdmin bypasses access control and accesses any prompt → 200 OK.

        Expected: SuperAdmin calls GET /prompts/get/{prompt_b1_id} (from different org)
                  Should return 200 and the prompt (access control bypassed)
        """
        superadmin_token = login_tokens.get("superadmin")
        assert superadmin_token, "SuperAdmin token not found in login_tokens"
        headers = {"Authorization": f"Bearer {superadmin_token}"}

        # SuperAdmin accesses prompt_b1 (from org_b)
        prompt_b1_id = setup_multi_org_prompts["prompts"]["b1"]["id"]
        response = client.get(f"/prompts/get/{prompt_b1_id}", headers=headers)
        assert response.status_code == 200, (
            f"SuperAdmin should access any prompt, got {response.status_code}: {response.text}"
        )

        prompt = response.json()
        assert prompt["id"] == prompt_b1_id, f"Expected prompt {prompt_b1_id}, got {prompt['id']}"

        print("[OK] SuperAdmin accesses prompt from different org → 200 (bypass)")
