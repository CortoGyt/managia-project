from datetime import datetime, timezone

import pytest
from bson import ObjectId


@pytest.mark.usage
class TestUsageEndpoints:
    """Tests for the /usage endpoints (per-user and hierarchical usage reporting)."""

    def test_my_usage_requires_auth(self, client):
        """Unauthenticated request to /usage/my-usage must be rejected."""
        response = client.get("/usage/my-usage")
        assert response.status_code in [401, 403]

    def test_my_usage_returns_structure(self, client, login_tokens):
        """Authenticated user gets a valid UserGlobalUsage response structure."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/my-usage", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "details" in data
        assert isinstance(data["details"], list)

    def test_hierarchy_requires_auth(self, client):
        """Unauthenticated request to /usage/hierarchy must be rejected."""
        response = client.get("/usage/hierarchy")
        assert response.status_code in [401, 403]

    def test_hierarchy_returns_structure(self, client, login_tokens):
        """Hierarchy usage endpoint returns expected dict keys."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/hierarchy", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "access_level" in data

    def test_hierarchy_options_requires_auth(self, client):
        """Unauthenticated request to /usage/hierarchy-options must be rejected."""
        response = client.get("/usage/hierarchy-options")
        assert response.status_code in [401, 403]

    def test_hierarchy_options_returns_structure(self, client, login_tokens):
        """Hierarchy options endpoint returns a filterable dict."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/hierarchy-options", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), dict)

    def test_hierarchy_filtered_requires_auth(self, client):
        """Unauthenticated request to /usage/hierarchy-filtered must be rejected."""
        response = client.get("/usage/hierarchy-filtered")
        assert response.status_code in [401, 403]

    def test_hierarchy_filtered_no_filter(self, client, login_tokens):
        """Filtered endpoint with no query params falls back to role-based scope."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/hierarchy-filtered", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "access_level" in data

    def test_hierarchy_scoping_by_role(self, client, login_tokens):
        """Each role sees data   formateur and student should not error, just see less."""
        for role in ["formateur", "student"]:
            headers = {"Authorization": f"Bearer {login_tokens[role]}"}
            response = client.get("/usage/hierarchy", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert "access_level" in data

    def test_my_current_month_usage_requires_auth(self, client):
        """Unauthenticated request to /usage/my-current-month must be rejected."""
        response = client.get("/usage/my-current-month")
        assert response.status_code in [401, 403]

    def test_my_current_month_usage_returns_structure(self, client, login_tokens):
        """Authenticated user gets a valid UserGlobalUsage response for current month."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/usage/my-current-month", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "details" in data
        assert isinstance(data["details"], list)

    def test_my_current_month_usage_only_current_user(self, client, login_tokens, mongo_access, doc_tracker):
        """Current month usage endpoint returns ONLY authenticated user's records, not other users'."""
        # ============================================================
        # SETUP: Create two distinct users with usage records
        # ============================================================
        user_a_email = "test.formateur@test.com"  # Formateur role
        user_b_email = "test.forme@test.com"      # Formé/student role

        # Get tokens for both users
        token_a = login_tokens["formateur"]
        token_b = login_tokens["student"]
        assert token_a, "Formateur token not available"
        assert token_b, "Student token not available"

        # Anchor on day 1 of the current month so this test never depends on
        # which month it actually runs in (a hardcoded month expires silently).
        month_start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        # Create usage records for User A (formateur) in current month
        # These records should appear when User A calls the endpoint
        user_a_records = [
            {
                "user_email": user_a_email,
                "modelused": "gpt-4",
                "cost": 1.5,
                "tokens_in": 100,
                "tokens_out": 50,
                "created_at": month_start.replace(hour=10, minute=30)  # day 1, current month
            },
            {
                "user_email": user_a_email,
                "modelused": "dall-e-3",
                "cost": 2.0,
                "tokens_in": 100,
                "tokens_out": 0,
                "created_at": month_start.replace(hour=14, minute=45)  # day 1, current month
            }
        ]

        # Create usage records for User B (student) in current month
        # These records should NOT appear when User A calls the endpoint
        user_b_records = [
            {
                "user_email": user_b_email,
                "modelused": "gpt-3.5",
                "cost": 0.8,
                "tokens_in": 50,
                "tokens_out": 25,
                "created_at": month_start.replace(hour=11, minute=0)  # day 1, current month
            },
            {
                "user_email": user_b_email,
                "modelused": "mistral-small",
                "cost": 1.0,
                "tokens_in": 75,
                "tokens_out": 30,
                "created_at": month_start.replace(hour=16, minute=30)  # day 1, current month
            }
        ]

        # Insert User A's records
        for rec in user_a_records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Insert User B's records
        for rec in user_b_records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # ============================================================
        # TEST: User A calls endpoint and verifies data isolation
        # ============================================================
        headers_a = {"Authorization": f"Bearer {token_a}"}
        response = client.get("/usage/my-current-month", headers=headers_a)
        assert response.status_code == 200

        data = response.json()
        assert "total_cost" in data, "Response missing total_cost"
        assert "total_requests" in data, "Response missing total_requests"
        assert "details" in data, "Response missing details"

        # ============================================================
        # ASSERTIONS: User A's data only, not User B's
        # ============================================================
        details = data["details"]

        # Should have exactly 2 records (User A's records)
        assert len(details) == 2, f"Expected 2 records for User A, got {len(details)}"

        # Extract model names from result
        result_models = sorted([item["modelused"] for item in details])
        expected_models = sorted(["gpt-4", "dall-e-3"])
        assert result_models == expected_models, \
            f"User A should have records for {expected_models}, but got {result_models}"

        # Verify costs match User A's records exactly
        result_costs = sorted([item["cost"] for item in details])
        expected_costs = sorted([1.5, 2.0])
        assert result_costs == expected_costs, \
            f"User A's costs should be {expected_costs}, but got {result_costs}"

        # Verify User B's distinctive records are NOT in the result
        result_models_set = {item["modelused"] for item in details}
        user_b_models = {"gpt-3.5", "mistral-small"}
        assert not (user_b_models & result_models_set), \
            f"User A's result should not contain User B's models {user_b_models}, but got {result_models_set}"

        # Verify total_cost sums correctly to User A's records only
        expected_total_cost = 1.5 + 2.0
        assert data["total_cost"] == round(expected_total_cost, 4), \
            f"Expected total_cost {round(expected_total_cost, 4)}, got {data['total_cost']}"

        # ============================================================
        # SYMMETRY CHECK: User B also sees only their data
        # ============================================================
        headers_b = {"Authorization": f"Bearer {token_b}"}
        response_b = client.get("/usage/my-current-month", headers=headers_b)
        assert response_b.status_code == 200

        data_b = response_b.json()
        details_b = data_b["details"]

        # User B should see exactly their 2 records
        assert len(details_b) == 2, f"Expected 2 records for User B, got {len(details_b)}"

        # Verify User B sees their own records
        result_models_b = sorted([item["modelused"] for item in details_b])
        expected_models_b = sorted(["gpt-3.5", "mistral-small"])
        assert result_models_b == expected_models_b, \
            f"User B should have records for {expected_models_b}, but got {result_models_b}"

        # Verify User B's total_cost is correct
        expected_total_cost_b = 0.8 + 1.0
        assert data_b["total_cost"] == round(expected_total_cost_b, 4), \
            f"Expected User B total_cost {round(expected_total_cost_b, 4)}, got {data_b['total_cost']}"

        # Most importantly: User B's result does NOT contain User A's distinctive records
        result_costs_b = sorted([item["cost"] for item in details_b])
        user_a_costs = {1.5, 2.0}
        result_costs_b_set = set(result_costs_b)
        assert not (user_a_costs & result_costs_b_set), \
            f"User B's result should not contain User A's cost values {user_a_costs}, but got {result_costs_b_set}"
