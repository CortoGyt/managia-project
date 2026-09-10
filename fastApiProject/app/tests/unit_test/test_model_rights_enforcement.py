"""
Tests for validate_model_rights() enforcement and integration with generation endpoints.

Tests cover:
1. Unit tests for validate_model_rights() behavior
2. Integration tests proving the block happens BEFORE expensive API calls (EdenAI, etc.)
3. Verification that Admin/SuperAdmin bypass works end-to-end
"""

from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from app.api.dependencies import validate_model_rights
from app.models.users_model import UserDisplay
from fastapi import HTTPException, status

# ============================================================================
# UNIT TESTS FOR validate_model_rights()
# ============================================================================

class TestValidateModelRightsUnit:
    """Unit tests for the validate_model_rights() function."""

    @pytest.mark.asyncio
    async def test_superadmin_bypass_no_session(self):
        """SuperAdmin with NO session rights should bypass check (not raise 403)."""
        # Setup: SuperAdmin user with no model rights
        user = UserDisplay(
            id="user123",
            email="admin@test.com",
            roles=["SuperAdmin"],
            organism_id="org123"
        )

        # Mock resolve_model_rights to return empty set (no session allocation)
        # Note: resolve_model_rights is imported in dependencies.py, so patch it there
        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = set()  # Empty   no rights

            # Should NOT raise, should return None (successful bypass)
            result = await validate_model_rights(user, "gpt-4o-mini")
            assert result is None  # No exception raised

    @pytest.mark.asyncio
    async def test_admin_bypass_no_session(self):
        """Admin with NO session rights should bypass check (not raise 403)."""
        user = UserDisplay(
            id="user123",
            email="admin@test.com",
            roles=["Admin"],
            organism_id="org123"
        )

        # Mock should not even be called (admin bypasses before calling resolve)
        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = set()

            result = await validate_model_rights(user, "gpt-4o-mini")
            assert result is None
            # Confirm resolve_model_rights was NOT called (bypass worked)
            mock_resolve.assert_not_called()

    @pytest.mark.asyncio
    async def test_forme_with_model_in_rights(self):
        """Formé with model in resolved rights should pass (no exception)."""
        user = UserDisplay(
            id="user456",
            email="forme@test.com",
            roles=["Formé"],
            organism_id="org123"
        )

        # Mock resolve_model_rights to return the requested model
        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = {"gpt-4o-mini", "claude-3-opus"}

            result = await validate_model_rights(user, "gpt-4o-mini")
            assert result is None  # No exception
            mock_resolve.assert_called_once()

    @pytest.mark.asyncio
    async def test_forme_without_model_in_rights(self):
        """Formé without model in resolved rights should raise 403."""
        user = UserDisplay(
            id="user456",
            email="forme@test.com",
            roles=["Formé"],
            organism_id="org123"
        )

        # Mock resolve_model_rights to return different models (not the requested one)
        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = {"mistral-small"}  # gpt-4o-mini NOT included

            with pytest.raises(HTTPException) as exc_info:
                await validate_model_rights(user, "gpt-4o-mini")

            # Verify 403 status and French error message
            assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
            assert "Vous n'avez pas accès à ce modèle" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_formateur_with_model_in_rights(self):
        """Formateur with model in resolved rights should pass."""
        user = UserDisplay(
            id="user789",
            email="formateur@test.com",
            roles=["Formateur"],
            organism_id="org123"
        )

        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = {"dall-e-3", "stable-diffusion-3"}

            result = await validate_model_rights(user, "dall-e-3")
            assert result is None
            mock_resolve.assert_called_once()

    @pytest.mark.asyncio
    async def test_formateur_without_model_in_rights(self):
        """Formateur without model in resolved rights should raise 403."""
        user = UserDisplay(
            id="user789",
            email="formateur@test.com",
            roles=["Formateur"],
            organism_id="org123"
        )

        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = set()  # Empty rights

            with pytest.raises(HTTPException) as exc_info:
                await validate_model_rights(user, "dall-e-3")

            assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.asyncio
    async def test_forme_with_empty_rights(self):
        """Formé with NO session rights (empty set) should raise 403."""
        user = UserDisplay(
            id="user456",
            email="forme@test.com",
            roles=["Formé"],
            organism_id="org123"
        )

        with patch('app.services.model_rights_resolver.resolve_model_rights') as mock_resolve:
            mock_resolve.return_value = set()  # Completely empty

            with pytest.raises(HTTPException) as exc_info:
                await validate_model_rights(user, "gpt-4o-mini")

            assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN


# ============================================================================
# INTEGRATION TESTS: Prove block happens BEFORE expensive calls
# ============================================================================

class TestModelRightsIntegrationEndpointBlock:
    """Integration tests proving model rights check blocks before expensive API calls."""

    def test_create_prompt_blocks_restricted_model_before_edenai_call(self, client, mongo_access, doc_tracker):
        """
        Integration: POST /prompts/create_prompt/{restricted_model} as Formé
        - User has session with access to model A only
        - Request model B (not in allocation)
        - Assert: 403 response
        - Assert: EdenAI mock was NEVER called (proves early block)
        """
        from datetime import timedelta
        from uuid import uuid4

        from app.core.security import hash_password
        from bson import ObjectId

        org_id = ObjectId('69c2ab6efc63cb82d941e919')
        unique_email = f"forme.blocked.{uuid4().hex[:8]}@test.com"

        # Setup: Create test user (Formé)
        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "Forme",
            "is_active": True,
            "is_configured": True,
            "matricule": "TEST-BLOCK-001",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        # Create test group with Formé as member
        group_doc = {
            "name": "Test Group Block",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        # Create session with model A only (not model B)
        now = datetime.now(timezone.utc)
        session_doc = {
            "name": "Test Session Block",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group_id,
            "organization_id": org_id,  # CRITICAL: use organization_id not organism_id
            "model_allocation": ["gpt-4o-mini"],  # Only model A
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        doc_tracker.track("sessions", session_result.inserted_id)

        # Authenticate as Formé via /auth/token endpoint
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
        token = login_resp.json()["access_token"]

        # Mock EdenAI client to track if it's called
        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # Request model B (not in session allocation)
            response = client.post(
                "/prompts/create_prompt/mistral-small",  # Model B (restricted)
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # Assert: 403 response
            assert response.status_code == status.HTTP_403_FORBIDDEN, f"Expected 403, got {response.status_code}: {response.json()}"
            assert "Vous n'avez pas accès" in response.json()["detail"]

            # Assert: EdenAI was NEVER called (block happened early)
            mock_call.assert_not_called()

    def test_create_prompt_allows_allocated_model_and_calls_edenai(self, client, mongo_access, doc_tracker):
        """
        Integration: POST /prompts/create_prompt/{allocated_model} as Formé
        - User has session with access to model A
        - Request model A (is in allocation)
        - Assert: Success (2xx)
        - Assert: EdenAI mock WAS called (proves no block)
        """
        from datetime import timedelta

        from app.core.security import hash_password
        from bson import ObjectId

        org_id = ObjectId('69c2ab6efc63cb82d941e919')

        forme_user = {
            "email": "forme.allowed@test.com",
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "Forme",
            "is_active": True,
            "is_configured": True,
            "matricule": "TEST-ALLOW-001",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        group_doc = {
            "name": "Test Group Allow",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        now = datetime.now(timezone.utc)
        session_doc = {
            "name": "Test Session Allow",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group_id,
            "organization_id": org_id,  # CRITICAL: use organization_id not organism_id
            "model_allocation": ["gpt-4o-mini"],  # Model IS in allocation
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        doc_tracker.track("sessions", session_result.inserted_id)

        # Authenticate as Formé via /auth/token
        login_resp = client.post(
            "/auth/token",
            data={"username": "forme.allowed@test.com", "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # Request model A (which IS in allocation)
            response = client.post(
                "/prompts/create_prompt/gpt-4o-mini",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # Assert: Success (should be 201)
            assert response.status_code in [200, 201], f"Expected 2xx, got {response.status_code}: {response.json()}"

            # Assert: EdenAI WAS called (block did NOT happen)
            mock_call.assert_called()

    def test_superadmin_bypasses_allocation_check_end_to_end(self, client, mongo_access, doc_tracker):
        """
        Integration: POST /prompts/create_prompt/{any_model} as SuperAdmin
        - SuperAdmin has NO sessions
        - Request any org-level model
        - Assert: Success (not blocked by allocation check)
        - Assert: EdenAI was called (bypass worked)
        """
        from uuid import uuid4

        from app.core.security import hash_password
        from bson import ObjectId

        org_id = ObjectId('69c2ab6efc63cb82d941e919')
        unique_email = f"admin.bypass.{uuid4().hex[:8]}@test.com"

        admin_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["SuperAdmin"],
            "organism_id": org_id,
            "prenom": "Super",
            "nom": "Admin",
            "is_active": True,
            "is_configured": True,
            "matricule": "TEST-ADMIN-BYPASS",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(admin_user)
        doc_tracker.track("users", user_result.inserted_id)

        # Ensure org has preferences with allowed models (required for org-level check)
        # Even though SuperAdmin bypasses user-level checks, org-level check still applies
        pref_doc = {
            "organism_id": org_id,
            "allowed_models": ["gpt-4o-mini", "mistral-small", "dall-e-3"],
            "updated_at": datetime.now(timezone.utc)
        }
        pref_result = mongo_access.preference_collection.update_one(
            {"organism_id": org_id},
            {"$set": pref_doc},
            upsert=True
        )
        doc_tracker.track("preference", pref_result.upserted_id) if pref_result.upserted_id else None

        # NO sessions created for SuperAdmin (intentional   testing bypass of user-level allocation)

        # Authenticate as SuperAdmin via /auth/token
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            # SuperAdmin requests a model (any model in org's allowed list)
            response = client.post(
                "/prompts/create_prompt/gpt-4o-mini",
                params={"page": "test"},
                data={"user_prompt": "Test prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # Assert: Success (user-level allocation check was bypassed)
            assert response.status_code in [200, 201], f"Expected 2xx, got {response.status_code}: {response.json()}"

            # Assert: EdenAI was called (confirmed bypass)
            mock_call.assert_called()


# ============================================================================
# INTEGRATION TESTS: /compare endpoint (dual model validation)
# ============================================================================

class TestModelRightsCompareEndpoint:
    """Integration tests for POST /compare with dual model validation."""

    def test_compare_blocks_if_first_model_restricted(self, client, mongo_access, doc_tracker):
        """POST /compare blocks if Formé lacks access to model_id_1."""
        from datetime import timedelta
        from uuid import uuid4

        from app.core.security import hash_password
        from bson import ObjectId

        org_id = ObjectId('69c2ab6efc63cb82d941e919')
        unique_email = f"forme.compare1.{uuid4().hex[:8]}@test.com"

        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "Forme",
            "is_active": True,
            "is_configured": True,
            "matricule": "TEST-CMP1-001",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        group_doc = {
            "name": "Test Group Compare1",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        now = datetime.now(timezone.utc)
        session_doc = {
            "name": "Test Session Compare1",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["mistral-small"],  # Only mistral, not gpt-4o-mini
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        doc_tracker.track("sessions", session_result.inserted_id)

        # Authenticate as Formé via /auth/token
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            response = client.post(
                "/prompts/compare",
                params={"model_id_1": "gpt-4o-mini", "model_id_2": "mistral-small", "page": "test"},
                data={"user_prompt": "Compare prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # Should block because model_id_1 is not in allocation
            assert response.status_code == status.HTTP_403_FORBIDDEN, f"Expected 403, got {response.status_code}: {response.json()}"

    def test_compare_blocks_if_second_model_restricted(self, client, mongo_access, doc_tracker):
        """POST /compare blocks if Formé lacks access to model_id_2."""
        from datetime import timedelta
        from uuid import uuid4

        from app.core.security import hash_password
        from bson import ObjectId

        org_id = ObjectId('69c2ab6efc63cb82d941e919')
        unique_email = f"forme.compare2.{uuid4().hex[:8]}@test.com"

        forme_user = {
            "email": unique_email,
            "hashed_password": hash_password("testtest"),
            "roles": ["Formé"],
            "organism_id": org_id,
            "prenom": "Test",
            "nom": "Forme",
            "is_active": True,
            "is_configured": True,
            "matricule": "TEST-CMP2-001",
            "created_at": datetime.now(timezone.utc)
        }
        user_result = mongo_access.users_collection.insert_one(forme_user)
        user_id = user_result.inserted_id
        doc_tracker.track("users", user_id)

        group_doc = {
            "name": "Test Group Compare2",
            "organism_id": org_id,
            "membres": [str(user_id)],
            "created_at": datetime.now(timezone.utc)
        }
        group_result = mongo_access.group_collection.insert_one(group_doc)
        group_id = group_result.inserted_id
        doc_tracker.track("group", group_id)

        now = datetime.now(timezone.utc)
        session_doc = {
            "name": "Test Session Compare2",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group_id,
            "organization_id": org_id,
            "model_allocation": ["gpt-4o-mini"],  # Only gpt-4o-mini, not mistral
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        }
        session_result = mongo_access.sessions_collection.insert_one(session_doc)
        doc_tracker.track("sessions", session_result.inserted_id)

        # Authenticate as Formé via /auth/token
        login_resp = client.post(
            "/auth/token",
            data={"username": unique_email, "password": "testtest"}  # pragma: allowlist secret
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
        token = login_resp.json()["access_token"]

        with patch('app.connector.eden_client.EdenAIClient.call_factory_model') as mock_call:
            mock_call.return_value = {"generated_text": "Mock response", "cost": 0.01}

            response = client.post(
                "/prompts/compare",
                params={"model_id_1": "gpt-4o-mini", "model_id_2": "mistral-small", "page": "test"},
                data={"user_prompt": "Compare prompt"},
                headers={"Authorization": f"Bearer {token}"}
            )

            # Should block because model_id_2 is not in allocation
            assert response.status_code == status.HTTP_403_FORBIDDEN, f"Expected 403, got {response.status_code}: {response.json()}"
