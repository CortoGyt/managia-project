"""
Integration tests for monthly budget cap enforcement.

Tests verify that:
1. Users cannot exceed their €20 monthly budget
2. HTTP 402 is returned when budget is exceeded
3. EdenAI is NEVER called for requests that exceed the budget
4. Warning headers appear when at 95% of budget (but under limit)
5. Normal requests (well under budget) work without budget headers
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from bson import ObjectId
from starlette.testclient import TestClient

from app.models.users_model import UserDisplay
from app.core.security import hash_password
from app.tests.conftest import ID_ORG_TEST


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def test_user() -> UserDisplay:
    """Create a test user object."""
    return UserDisplay(
        email="testuser@budget.example",
        organism_id="org123",
        roles=["Formateur"]
    )


@pytest.fixture
def test_user_no_budget() -> UserDisplay:
    """Create a test user with no budget usage."""
    return UserDisplay(
        email="nobudget@budget.example",
        organism_id="org456",
        roles=["Formateur"]
    )


# ============================================================================
# UNIT TESTS for check_budget dependency
# ============================================================================

@pytest.mark.asyncio
async def test_check_budget_allows_under_limit():
    """Budget check should allow request when usage is well under limit."""
    from app.api.dependencies import check_budget
    from fastapi import Response

    test_user = UserDisplay(
        email="under@limit.example",
        organism_id="org123",
        roles=["Formateur"]
    )

    # Mock usage_crud to return low usage
    with patch("app.crud.usage_crud.UsageCRUD.get_current_month_usage", new_callable=AsyncMock) as mock_get_usage:
        mock_get_usage.return_value = {
            "total_cost": 5.0,
            "total_requests": 10,
            "details": []
        }

        response = Response()
        result = await check_budget(response, test_user)

        # Should return the user unmodified
        assert result.email == test_user.email
        # No warning headers should be set
        assert "X-Budget-Warning" not in response.headers
        assert "X-Budget-Remaining" not in response.headers


@pytest.mark.asyncio
async def test_check_budget_warns_at_95_percent():
    """Budget check should set warning headers when at 95% of cap."""
    from app.api.dependencies import check_budget
    from fastapi import Response

    test_user = UserDisplay(
        email="warning@limit.example",
        organism_id="org123",
        roles=["Formateur"]
    )

    # 95% of €20 = €19.00
    with patch("app.crud.usage_crud.UsageCRUD.get_current_month_usage", new_callable=AsyncMock) as mock_get_usage:
        mock_get_usage.return_value = {
            "total_cost": 19.0,
            "total_requests": 100,
            "details": []
        }

        response = Response()
        result = await check_budget(response, test_user)

        # Should return the user
        assert result.email == test_user.email
        # Warning headers SHOULD be set
        assert response.headers.get("X-Budget-Warning") == "true"
        assert response.headers.get("X-Budget-Remaining") == "1.0"


@pytest.mark.asyncio
async def test_check_budget_blocks_at_limit():
    """Budget check should raise 402 when usage >= cap."""
    from app.api.dependencies import check_budget
    from fastapi import Response, HTTPException

    test_user = UserDisplay(
        email="over@limit.example",
        organism_id="org123",
        roles=["Formateur"]
    )

    # Exactly at cap
    with patch("app.crud.usage_crud.UsageCRUD.get_current_month_usage", new_callable=AsyncMock) as mock_get_usage:
        mock_get_usage.return_value = {
            "total_cost": 20.0,
            "total_requests": 200,
            "details": []
        }

        response = Response()
        with pytest.raises(HTTPException) as exc_info:
            await check_budget(response, test_user)

        # Should be 402 Payment Required
        assert exc_info.value.status_code == 402
        assert "Monthly budget exceeded" in exc_info.value.detail
        assert "€20.0" in exc_info.value.detail  # Current usage
        assert "€20.0" in exc_info.value.detail  # Cap


@pytest.mark.asyncio
async def test_check_budget_blocks_over_limit():
    """Budget check should raise 402 when usage exceeds cap."""
    from app.api.dependencies import check_budget
    from fastapi import Response, HTTPException

    test_user = UserDisplay(
        email="overover@limit.example",
        organism_id="org123",
        roles=["Formateur"]
    )

    # Over cap
    with patch("app.crud.usage_crud.UsageCRUD.get_current_month_usage", new_callable=AsyncMock) as mock_get_usage:
        mock_get_usage.return_value = {
            "total_cost": 25.50,
            "total_requests": 250,
            "details": []
        }

        response = Response()
        with pytest.raises(HTTPException) as exc_info:
            await check_budget(response, test_user)

        assert exc_info.value.status_code == 402
        assert "€25.5" in exc_info.value.detail


# ============================================================================
# INTEGRATION TESTS for endpoints with budget enforcement
# ============================================================================

@pytest.mark.asyncio
async def test_budget_enforcement_blocks_edenai_call_when_over_cap(
    client, mongo_access, doc_tracker
):
    """
    CRITICAL: When user exceeds budget cap (€20+), the /create_prompt endpoint
    should return 402 WITHOUT calling EdenAI.

    This test verifies budget enforcement happens PRE-call to prevent
    expensive external API charges when user is over budget.
    """
    from datetime import datetime, timezone
    from unittest.mock import MagicMock, patch
    from app.core.security import hash_password

    # 1. Create a test user with known credentials for auth
    user_email = "budget.over.cap@test.example"
    user_password = "testtest123"  # pragma: allowlist secret
    org_id = ID_ORG_TEST

    user = mongo_access.users_collection.insert_one({
        "email": user_email,
        "hashed_password": hash_password(user_password),
        "nom": "TestUser",
        "prenom": "BudgetOver",
        "roles": ["Formateur"],
        "organism_id": org_id,
        "is_active": True,
        "is_configured": True,
        "matricule": "BUDGET-OVER-001",  # Required by User model
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("users", user.inserted_id)

    # 2. Clear any existing usage records for this user (cleanup from prior test runs)
    mongo_access.prompt_db.delete_many({"user_email": user_email})
    mongo_access.image_db.delete_many({"user_email": user_email})
    mongo_access.video_db.delete_many({"user_email": user_email})

    # 3. Log in the test user to get an auth token
    login_resp = client.post(
        "/auth/token",
        data={"username": user_email, "password": user_password}
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
    auth_token = login_resp.json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {auth_token}"}

    # 4. Seed usage data totaling exactly €20.00 for current calendar month
    now = datetime.now(timezone.utc)

    # Insert €10 prompt usage
    prompt_doc = mongo_access.prompt_db.insert_one({
        "user_email": user_email,
        "modelused": "gpt-4",
        "prompt": "test prompt for budget block",
        "generated_response": "response",
        "cost": 10.0,
        "tokens_in": 50,
        "tokens_out": 100,
        "created_at": now,
        "type": "text"
    })
    doc_tracker.track("prompt", prompt_doc.inserted_id)

    # Insert €10 image usage
    image_doc = mongo_access.image_db.insert_one({
        "user_email": user_email,
        "modelused": "dall-e-3",
        "cost": 10.0,
        "image_url": "http://example.com/image.png",
        "created_at": now,
        "type": "image"
    })
    doc_tracker.track("image", image_doc.inserted_id)

    # 5. Mock EdenAI call with a MagicMock to track invocations
    with patch("app.connector.eden_client.EdenAIClient.call_factory_model") as mock_eden:
        # Setup mock to return a response (in case somehow it gets called)
        mock_eden.return_value = {
            "result": "Should not reach here",
            "cost": 0.50,
            "provider": "openai"
        }

        # 6. Send authenticated request to /create_prompt while over budget
        response = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test",
            headers=auth_headers,
            data={"user_prompt": "This should be blocked by budget check"}
        )

        # 7. CRITICAL ASSERTION: Response should be 402 Payment Required
        assert response.status_code == 402, (
            f"Expected 402, got {response.status_code}. "
            f"Response: {response.json()}"
        )

        # 8. Verify response body includes actual usage and cap
        resp_json = response.json()
        assert "Monthly budget exceeded" in resp_json.get("detail", "")
        assert "€20" in resp_json.get("detail", "")  # Should mention cap

        # 9. **MOST IMPORTANT**: Verify EdenAI was NEVER called
        # This proves budget check happens BEFORE the expensive external call
        assert mock_eden.call_count == 0, (
            f"EdenAI should NOT have been called when budget exceeded, "
            f"but call_count={mock_eden.call_count}. "
            f"Call args: {mock_eden.call_args_list}"
        )


@pytest.mark.asyncio
async def test_budget_enforcement_sets_warning_headers_at_95_percent(
    client, mongo_access, doc_tracker
):
    """
    When user reaches 95% of budget cap (€19+), the /create_prompt endpoint
    should:
    1. Allow the request to proceed (200 response)
    2. Set X-Budget-Warning: true header
    3. Set X-Budget-Remaining header with correct remaining amount
    4. EdenAI SHOULD be called (request is not blocked)
    """
    from datetime import datetime, timezone
    from unittest.mock import MagicMock, patch
    from app.core.security import hash_password

    # 1. Create a test user with known credentials
    user_email = "budget.warning@test.example"
    user_password = "testtest456"  # pragma: allowlist secret
    org_id = ID_ORG_TEST

    user = mongo_access.users_collection.insert_one({
        "email": user_email,
        "hashed_password": hash_password(user_password),
        "nom": "TestUser",
        "prenom": "BudgetWarning",
        "roles": ["Formateur"],
        "organism_id": org_id,
        "is_active": True,
        "is_configured": True,
        "matricule": "BUDGET-WARN-001",  # Required by User model
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("users", user.inserted_id)

    # 2. Clear any existing usage records for this user (cleanup from prior test runs)
    mongo_access.prompt_db.delete_many({"user_email": user_email})
    mongo_access.image_db.delete_many({"user_email": user_email})
    mongo_access.video_db.delete_many({"user_email": user_email})

    # 3. Log in the test user to get an auth token
    login_resp = client.post(
        "/auth/token",
        data={"username": user_email, "password": user_password}
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
    auth_token = login_resp.json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {auth_token}"}

    # 3.5. Create test group and session for model rights validation
    from datetime import timedelta
    user_doc = mongo_access.users_collection.find_one({"email": user_email})
    user_id = user_doc["_id"]

    group = mongo_access.group_collection.insert_one({
        "name": "Test Group Budget Warning",
        "organism_id": org_id,
        "membres": [str(user_id)],
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("group", group.inserted_id)

    now_for_session = datetime.now(timezone.utc)
    session = mongo_access.sessions_collection.insert_one({
        "name": "Test Session Budget Warning",
        "start_time": now_for_session - timedelta(hours=1),
        "end_time": now_for_session + timedelta(hours=1),
        "group_id": group.inserted_id,
        "organization_id": org_id,
        "model_allocation": ["gpt-4o-mini"],
        "status": "À venir",
        "is_active": True,
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("sessions", session.inserted_id)

    # 4. Seed usage data totaling €19.00 (95% of €20 cap, in warning zone)
    now = datetime.now(timezone.utc)
    prompt_doc = mongo_access.prompt_db.insert_one({
        "user_email": user_email,
        "modelused": "gpt-4",
        "prompt": "test prompt for budget warning",
        "generated_response": "response",
        "cost": 19.0,  # At 95% threshold
        "tokens_in": 50,
        "tokens_out": 100,
        "created_at": now,
        "type": "text"
    })
    doc_tracker.track("prompt", prompt_doc.inserted_id)

    # 5. Mock EdenAI call to return a successful response
    # (Budget should not block this request, so EdenAI SHOULD be called)
    with patch("app.connector.eden_client.EdenAIClient.call_factory_model") as mock_eden:
        mock_eden.return_value = {
            "result": "Valid AI response",
            "cost": 0.10,
            "provider": "openai"
        }

        # 6. Send authenticated request to /create_prompt at warning threshold
        response = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test",
            headers=auth_headers,
            data={"user_prompt": "This should succeed with warning headers"}
        )

        # 7. Request should SUCCEED (200 or 201), not be blocked
        assert response.status_code in [200, 201], (
            f"Expected 200 or 201, got {response.status_code}. "
            f"Response: {response.json()}"
        )

        # 8. Verify warning headers are present
        assert response.headers.get("X-Budget-Warning") == "true", (
            f"X-Budget-Warning header should be 'true', "
            f"got '{response.headers.get('X-Budget-Warning')}'. "
            f"All headers: {dict(response.headers)}"
        )

        # 9. Verify remaining budget is shown (€20 - €19 = €1.00)
        remaining_str = response.headers.get("X-Budget-Remaining")
        assert remaining_str is not None, (
            f"X-Budget-Remaining header missing. "
            f"All headers: {dict(response.headers)}"
        )
        remaining = float(remaining_str)
        assert 0.99 <= remaining <= 1.01, (
            f"Remaining should be ~€1.00 (€20 cap - €19 usage), "
            f"got {remaining}"
        )

        # 10. Verify EdenAI WAS called (request was not blocked)
        assert mock_eden.call_count >= 1, (
            f"EdenAI should have been called at warning threshold, "
            f"but call_count={mock_eden.call_count}"
        )


@pytest.mark.asyncio
async def test_budget_enforcement_normal_case_no_headers(
    client, mongo_access, doc_tracker
):
    """
    When user is well under budget (e.g. €2 usage on €20 cap), the /create_prompt
    endpoint should:
    1. Allow the request to proceed (200 response)
    2. NOT set any budget warning headers
    3. EdenAI SHOULD be called (request is not blocked)
    """
    from datetime import datetime, timezone
    from unittest.mock import MagicMock, patch
    from app.core.security import hash_password

    # 1. Create a test user with known credentials
    user_email = "budget.normal@test.example"
    user_password = "testtest789"  # pragma: allowlist secret
    org_id = ID_ORG_TEST

    user = mongo_access.users_collection.insert_one({
        "email": user_email,
        "hashed_password": hash_password(user_password),
        "nom": "TestUser",
        "prenom": "BudgetNormal",
        "roles": ["Formateur"],
        "organism_id": org_id,
        "is_active": True,
        "is_configured": True,
        "matricule": "BUDGET-NORM-001",  # Required by User model
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("users", user.inserted_id)

    # 2. Clear any existing usage records for this user (cleanup from prior test runs)
    mongo_access.prompt_db.delete_many({"user_email": user_email})
    mongo_access.image_db.delete_many({"user_email": user_email})
    mongo_access.video_db.delete_many({"user_email": user_email})

    # 3. Log in the test user to get an auth token
    login_resp = client.post(
        "/auth/token",
        data={"username": user_email, "password": user_password}
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
    auth_token = login_resp.json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {auth_token}"}

    # 3.5. Create test group and session for model rights validation
    from datetime import timedelta
    user_doc = mongo_access.users_collection.find_one({"email": user_email})
    user_id = user_doc["_id"]

    group = mongo_access.group_collection.insert_one({
        "name": "Test Group Budget Normal",
        "organism_id": org_id,
        "membres": [str(user_id)],
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("group", group.inserted_id)

    now_for_session = datetime.now(timezone.utc)
    session = mongo_access.sessions_collection.insert_one({
        "name": "Test Session Budget Normal",
        "start_time": now_for_session - timedelta(hours=1),
        "end_time": now_for_session + timedelta(hours=1),
        "group_id": group.inserted_id,
        "organization_id": org_id,
        "model_allocation": ["gpt-4o-mini"],
        "status": "À venir",
        "is_active": True,
        "created_at": datetime.now(timezone.utc)
    })
    doc_tracker.track("sessions", session.inserted_id)

    # 4. Seed usage data totaling €2.00 (well under warning threshold of €19)
    now = datetime.now(timezone.utc)
    prompt_doc = mongo_access.prompt_db.insert_one({
        "user_email": user_email,
        "modelused": "gpt-4",
        "prompt": "test prompt for normal budget case",
        "generated_response": "response",
        "cost": 2.0,  # Well under budget
        "tokens_in": 50,
        "tokens_out": 100,
        "created_at": now,
        "type": "text"
    })
    doc_tracker.track("prompt", prompt_doc.inserted_id)

    # 5. Mock EdenAI call to return a successful response
    # (Budget should not block this request, so EdenAI SHOULD be called)
    with patch("app.connector.eden_client.EdenAIClient.call_factory_model") as mock_eden:
        mock_eden.return_value = {
            "result": "Valid AI response",
            "cost": 0.10,
            "provider": "openai"
        }

        # 6. Send authenticated request to /create_prompt with normal budget usage
        response = client.post(
            "/prompts/create_prompt/gpt-4o-mini?page=test",
            headers=auth_headers,
            data={"user_prompt": "This should succeed with no budget headers"}
        )

        # 7. Request should SUCCEED (200 or 201), not be blocked
        assert response.status_code in [200, 201], (
            f"Expected 200 or 201, got {response.status_code}. "
            f"Response: {response.json()}"
        )

        # 8. Verify NO budget warning headers are present
        assert "X-Budget-Warning" not in response.headers, (
            f"X-Budget-Warning header should not be present for normal usage, "
            f"but got '{response.headers.get('X-Budget-Warning')}'. "
            f"All headers: {dict(response.headers)}"
        )

        # 9. Verify NO budget remaining header is present
        assert "X-Budget-Remaining" not in response.headers, (
            f"X-Budget-Remaining header should not be present for normal usage, "
            f"but got '{response.headers.get('X-Budget-Remaining')}'. "
            f"All headers: {dict(response.headers)}"
        )

        # 10. Verify EdenAI WAS called (request was not blocked)
        assert mock_eden.call_count >= 1, (
            f"EdenAI should have been called for normal budget usage, "
            f"but call_count={mock_eden.call_count}"
        )
