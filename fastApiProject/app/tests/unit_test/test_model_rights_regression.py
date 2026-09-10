"""
Regression tests for model rights gap coverage.

Two gap areas:

**GAP 1   Union logic proven end-to-end via real HTTP:**
- Test A: Multiple overlapping sessions in same group with different model_allocations
  prove union works end-to-end (not just in mocked unit tests).
- Test B: Multiple overlapping sessions across different groups prove cross-group
  union works via real endpoints.
- Test C: Non-overlapping (expired) sessions correctly do NOT contribute to union,
  proving time-boundary logic holds at HTTP level.

**GAP 2   Budget × model-rights precedence explicitly locked in:**
- Test D: Over budget AND lacking rights returns 402 budget error (not 403 rights).
  Confirms budget check (Security dependency) runs before validate_model_rights
  (inside function body), per FastAPI guarantee.
- Test E: Over budget BUT has rights returns 402 budget error, confirming budget
  check blocks the request even when user has model rights (no short-circuit).

All tests use: mongo_access, doc_tracker, unique per-test emails (uuid4), mocked
EdenAI, and explicit session timing verification.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from app.core.security import hash_password
from app.tests.conftest import ID_ORG_TEST
from starlette import status

# ============================================================================
# GAP 1 TESTS: Union Logic End-to-End via Real HTTP
# ============================================================================

class TestModelRightsUnionLogicEndToEnd:
    """Prove resolve_model_rights union behavior works via real HTTP endpoints."""

    def test_union_across_overlapping_sessions_same_group(self, client, mongo_access, doc_tracker):
        """
        Formé in 1 group with 2 overlapping sessions granting different models.
        - Session 1: grants ["gpt-4o-mini"]
        - Session 2: grants ["dall-e-3"]
        Assert: Union works   both models succeed, third model blocked.
        """
        org_id = ID_ORG_TEST
        unique_email = f"regression.union.same.{uuid4().hex[:8]}@test.com"
        now = datetime.now(timezone.utc)

        # 1. Create Formé user
        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "UnionSame",
            "is_active": True,
            "is_configured": True,
            "matricule": f"REG-UNION-SAME-{uuid4().hex[:6]}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        # 2. Create 1 group
        group_doc = {
            "name": "Test Group Union Same",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        # 3. Create 2 overlapping sessions in same group with different model_allocations
        session_1_doc = {
            "name": "Session 1 - Text Models",
            "start_time": now - timedelta(hours=2),
            "end_time": now + timedelta(hours=2),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_1_result = mongo_access.sessions_collection.insert_one(session_1_doc)
        doc_tracker.track("sessions", session_1_result.inserted_id)

        session_2_doc = {
            "name": "Session 2 - Image Models",
            "start_time": now - timedelta(hours=1),  # Overlaps with session 1
            "end_time": now + timedelta(hours=1),   # Overlaps with session 1
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["dall-e-3"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_2_result = mongo_access.sessions_collection.insert_one(session_2_doc)
        doc_tracker.track("sessions", session_2_result.inserted_id)

        # 4. Login
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # 5. Assert: Model from Session 1 succeeds
            resp_1 = client.post(
                "/prompts/create_prompt/gpt-4o-mini",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_1.status_code in [200, 201], \
                f"Model from session 1 should succeed, got {resp_1.status_code}: {resp_1.json()}"

            # 6. Assert: Model from Session 2 succeeds (proves UNION, not "last session only")
            # Image generation via /images/generate-image/ with JSON body
            with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call_2:
                mock_call_2.return_value = {"image_url": "https://example.com/mock_image.png", "cost": 0.05}

                resp_2 = client.post(
                    "/images/generate-image/",
                    json={"prompt": "Test image prompt", "model_id": "dall-e-3"},
                    headers={"Authorization": f"Bearer {token}"}
                )
                assert resp_2.status_code in [200, 201], \
                    f"Model from session 2 should succeed (union), got {resp_2.status_code}: {resp_2.json()}"

            # 7. Assert: Model in NEITHER allocation is blocked (403)
            resp_denied = client.post(
                "/prompts/create_prompt/mistral-small",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_denied.status_code == status.HTTP_403_FORBIDDEN, \
                f"Model in neither allocation should be blocked, got {resp_denied.status_code}: {resp_denied.json()}"
            assert "Vous n'avez pas accès" in resp_denied.json()["detail"]

    def test_union_across_multiple_groups(self, client, mongo_access, doc_tracker):
        """
        Formé is member of 2 different groups, each with active session granting
        different model. Prove cross-group union works end-to-end.
        """
        org_id = ID_ORG_TEST
        unique_email = f"regression.union.multi.{uuid4().hex[:8]}@test.com"
        now = datetime.now(timezone.utc)

        # 1. Create Formé user
        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "UnionMulti",
            "is_active": True,
            "is_configured": True,
            "matricule": f"REG-UNION-MULTI-{uuid4().hex[:6]}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        # 2. Create 2 groups (both with this user as member)
        group_1_doc = {
            "name": "Test Group Multi 1",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_1_result = mongo_access.group_collection.insert_one(group_1_doc)
        group_1_id = group_1_result.inserted_id
        doc_tracker.track("group", group_1_id)

        group_2_doc = {
            "name": "Test Group Multi 2",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_2_result = mongo_access.group_collection.insert_one(group_2_doc)
        group_2_id = group_2_result.inserted_id
        doc_tracker.track("group", group_2_id)

        # 3. Create 2 sessions (one per group) with different model_allocations
        session_1_doc = {
            "name": "Session Group 1 - Text",
            "start_time": now - timedelta(hours=2),
            "end_time": now + timedelta(hours=2),
            "group_id": group_1_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_1_result = mongo_access.sessions_collection.insert_one(session_1_doc)
        doc_tracker.track("sessions", session_1_result.inserted_id)

        session_2_doc = {
            "name": "Session Group 2 - Image",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group_2_id,
            "organization_id": org_id,
            "model_allocation": ["dall-e-3"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_2_result = mongo_access.sessions_collection.insert_one(session_2_doc)
        doc_tracker.track("sessions", session_2_result.inserted_id)

        # 4. Login
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # 5. Model from Group 1 session succeeds
            resp_1 = client.post(
                "/prompts/create_prompt/gpt-4o-mini",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_1.status_code in [200, 201], \
                f"Model from group 1 session should succeed, got {resp_1.status_code}"

            # 6. Model from Group 2 session succeeds (proves CROSS-GROUP union)
            with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call_2:
                mock_call_2.return_value = {"image_url": "https://example.com/mock_image.png", "cost": 0.05}

                resp_2 = client.post(
                    "/images/generate-image/",
                    json={"prompt": "Test image prompt", "model_id": "dall-e-3"},
                    headers={"Authorization": f"Bearer {token}"}
                )
                assert resp_2.status_code in [200, 201], \
                    f"Model from group 2 session should succeed (cross-group union), got {resp_2.status_code}"

            # 7. Model in neither allocation blocked
            resp_denied = client.post(
                "/prompts/create_prompt/mistral-small",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_denied.status_code == status.HTTP_403_FORBIDDEN

    def test_non_overlapping_sessions_do_not_union(self, client, mongo_access, doc_tracker):
        """
        Formé in 1 group with 2 sessions:
        - Session 1: Currently active, grants ["gpt-4o-mini"]
        - Session 2: Already expired (ended in past), grants ["dall-e-3"]

        Assert: Session 1 model succeeds, Session 2 model is blocked (expired doesn't union).
        This proves time-boundary logic from resolver unit tests holds at HTTP level.
        """
        org_id = ID_ORG_TEST
        unique_email = f"regression.nonoverlap.{uuid4().hex[:8]}@test.com"
        now = datetime.now(timezone.utc)

        # 1. Create Formé user
        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "NoOverlap",
            "is_active": True,
            "is_configured": True,
            "matricule": f"REG-NONOVERLAP-{uuid4().hex[:6]}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        # 2. Create 1 group
        group_doc = {
            "name": "Test Group NoOverlap",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        # 3. Create 2 sessions with different time windows
        # Session 1: Currently active
        session_1_doc = {
            "name": "Session 1 - Active Now",
            "start_time": now - timedelta(hours=2),
            "end_time": now + timedelta(hours=2),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_1_result = mongo_access.sessions_collection.insert_one(session_1_doc)
        doc_tracker.track("sessions", session_1_result.inserted_id)

        # Session 2: Already expired (ended in past)
        session_2_doc = {
            "name": "Session 2 - Expired Past",
            "start_time": now - timedelta(hours=4),
            "end_time": now - timedelta(hours=1),  # Ended 1 hour ago   definitely expired
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["dall-e-3"],
            "status": "Terminée",
            "is_active": False,
            "created_at": datetime.now(timezone.utc)
        }
        session_2_result = mongo_access.sessions_collection.insert_one(session_2_doc)
        doc_tracker.track("sessions", session_2_result.inserted_id)

        # 4. Login
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # 5. Model from active session succeeds
            resp_active = client.post(
                "/prompts/create_prompt/gpt-4o-mini",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_active.status_code in [200, 201], \
                f"Model from active session should succeed, got {resp_active.status_code}"

            # 6. Model from expired session is blocked (NOT in union)
            resp_expired = client.post(
                "/images/generate-image/",
                json={"prompt": "Test image prompt", "model_id": "dall-e-3"},
                headers={"Authorization": f"Bearer {token}"}
            )
            assert resp_expired.status_code == status.HTTP_403_FORBIDDEN, \
                f"Model from expired session should be blocked (not in union), got {resp_expired.status_code}"
            assert "Vous n'avez pas accès" in resp_expired.json()["detail"]


# ============================================================================
# GAP 2 TESTS: Budget × Model-Rights Precedence
# ============================================================================

class TestBudgetModelRightsPrecedence:
    """Lock in budget × rights interaction behavior and precedence."""

    def test_over_budget_and_lacking_rights_returns_budget_error_not_rights_error(
        self, client, mongo_access, doc_tracker
    ):
        """
        User OVER budget (€20+) AND lacks model rights.
        Request a model they have NEITHER budget NOR rights for.
        Assert: 402 budget error (not 403 rights error).
        Confirms budget check (Security dependency) runs before validate_model_rights
        (which is called inside the function body). FastAPI Security() dependencies
        always execute before the route function body.
        """
        org_id = ID_ORG_TEST
        unique_email = f"regression.budget.first.{uuid4().hex[:8]}@test.com"
        now = datetime.now(timezone.utc)

        # 1. Create Formé user
        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "BudgetFirst",
            "is_active": True,
            "is_configured": True,
            "matricule": f"REG-BUDGET-FIRST-{uuid4().hex[:6]}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        # 2. Create group with this user as member
        group_doc = {
            "name": "Test Group Budget First",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        # 3. Create session granting ONLY model A (not model B)
        session_doc = {
            "name": "Session Model A Only",
            "start_time": now - timedelta(hours=2),
            "end_time": now + timedelta(hours=2),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],  # Only model A
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        doc_tracker.track("sessions", session_result.inserted_id)

        # 4. Seed usage data: user is AT/OVER budget (€20.50)
        # Clear any prior usage
        mongo_access.prompt_collection.delete_many({"user_email": unique_email})
        # Seed €20.50 in prompt usage
        usage_doc = mongo_access.prompt_collection.insert_one({
            "user_email": unique_email,
            "modelused": "gpt-4o-mini",
            "prompt": "seed-over-budget",
            "generated_response": "response",
            "cost": 20.50,
            "tokens_in": 100,
            "tokens_out": 100,
            "created_at": datetime.now(timezone.utc),
            "type": "text"
        })
        doc_tracker.track("prompt", usage_doc.inserted_id)

        # 5. Login
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
        token = login_resp.json()["access_token"]

        # 6. Request model B (not in allocation, not budgeted)
        # Budget check (Security dependency) fires BEFORE validate_model_rights
        # (inside function body), so should return 402, not 403
        response = client.post(
            "/prompts/create_prompt/mistral-small",  # Model B (not in allocation)
            params={"page": "test"},
            data={"user_prompt": "Test prompt"},
            headers={"Authorization": f"Bearer {token}"}
        )

        # 7. Assert 402 (budget), because budget check runs first as Security dependency
        assert response.status_code == status.HTTP_402_PAYMENT_REQUIRED, \
            f"Expected 402 (budget error), got {response.status_code}: {response.json()}"
        detail = response.json()["detail"]
        assert "Monthly budget exceeded" in detail or "budget" in detail.lower(), \
            f"Expected budget error message, got: {detail}"

    def test_over_budget_but_has_rights_returns_budget_error(
        self, client, mongo_access, doc_tracker
    ):
        """
        User OVER budget (€20+) but HAS model rights.
        Request a model they DO have rights to (but are over budget for).
        Assert: 402 budget error (not short-circuited by rights check).
        Confirms rights doesn't accidentally skip ALL error paths.
        """
        org_id = ID_ORG_TEST
        unique_email = f"regression.budget.second.{uuid4().hex[:8]}@test.com"
        now = datetime.now(timezone.utc)

        # 1. Create Formé user
        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "BudgetSecond",
            "is_active": True,
            "is_configured": True,
            "matricule": f"REG-BUDGET-SECOND-{uuid4().hex[:6]}",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        # 2. Create group
        group_doc = {
            "name": "Test Group Budget Second",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        # 3. Create session granting model A
        session_doc = {
            "name": "Session Model A",
            "start_time": now - timedelta(hours=2),
            "end_time": now + timedelta(hours=2),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],  # Model A (will have rights)
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        doc_tracker.track("sessions", session_result.inserted_id)

        # 4. Seed usage: user is OVER budget (€21.00)
        # Clear any prior usage
        mongo_access.prompt_collection.delete_many({"user_email": unique_email})
        # Seed €21.00 in prompt usage
        usage_doc = mongo_access.prompt_collection.insert_one({
            "user_email": unique_email,
            "modelused": "gpt-4o-mini",
            "prompt": "seed-over-budget-2",
            "generated_response": "response",
            "cost": 21.00,
            "tokens_in": 100,
            "tokens_out": 100,
            "created_at": datetime.now(timezone.utc),
            "type": "text"
        })
        doc_tracker.track("prompt", usage_doc.inserted_id)

        # 5. Login
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
        token = login_resp.json()["access_token"]

        # 6. Request model A (HAS rights, but no budget)
        # This should fail with 402 (budget error)
        response = client.post(
            "/prompts/create_prompt/gpt-4o-mini",  # Model A (has rights, over budget)
            params={"page": "test"},
            data={"user_prompt": "Test prompt"},
            headers={"Authorization": f"Bearer {token}"}
        )

        # 7. Assert 402 (budget), confirming rights check didn't short-circuit
        assert response.status_code == 402, \
            f"Expected 402 (budget error), got {response.status_code}: {response.json()}"
        detail = response.json()["detail"]
        assert "Monthly budget exceeded" in detail or "budget" in detail.lower(), \
            f"Expected budget error message, got: {detail}"
