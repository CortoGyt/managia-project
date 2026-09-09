import pytest
import time
import os
from fastApiProject.app.core.security import hash_password

@pytest.mark.auth
class TestLoginEndpoints:
    """Tests for the /login endpoints aligned with localized conftest."""

    def test_login_success_with_valid_credentials(self, client, superadmin_credentials):
        """Test successful login with valid credentials (from localized fixture)."""
        response = client.post(
            "/auth/token",
            data={
                "username": superadmin_credentials["email"],
                "password": superadmin_credentials["password"]
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"].lower() == "bearer"

    def test_login_fails_with_invalid_password(self, client, superadmin_credentials):
        """Test login fails with incorrect password."""
        response = client.post(
            "/auth/token",
            data={
                "username": superadmin_credentials["email"],
                "password": "WrongPassword123!"
            }
        )
        assert response.status_code == 401

    def test_login_fails_with_non_existent_user(self, client):
        """Test login fails with non-existent email."""
        response = client.post(
            "/auth/token",
            data={
                "username": "nonexistent@test.com",
                "password": "testtest"
            }
        )
        assert response.status_code == 401

    def test_login_fails_with_unconfigured_account(self, client, mongo_access, doc_tracker):
        """
        Test login fails for unconfigured user account.
        FIX: Uses hash_password() to prevent 'Invalid Salt' ValueError.
        Ensures test user is tracked for cleanup.
        """
        email = "unconfigured@test.com"
        user_data = {
            "email": email,
            "nom": "Test",
            "prenom": "Unconfigured",
            "matricule": "TEST-UNCFG-001",
            "hashed_password": hash_password("any_password"),
            "is_active": True,
            "is_configured": False,
            "roles": ["Admin"]
        }
        # Insert/replace and track for cleanup
        mongo_access.users_collection.replace_one({"email": email}, user_data, upsert=True)
        db_user = mongo_access.users_collection.find_one({"email": email})
        doc_tracker.track("users", db_user["_id"])
        response = client.post("/auth/token", data={"username": email, "password": "any_password"})
        assert response.status_code in [400, 401]

    def test_logout_clears_cookie(self, client, login_tokens):
        """Test that logout endpoint clears the auth."""
        token = login_tokens.get("superadmin")
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/auth/logout", headers=headers)

        assert response.status_code == 200
        assert "successfully" in response.json()["message"].lower()

    def test_protected_route_with_valid_token(self, client, login_tokens):
        """Test access with valid token from session-fixture."""
        token = login_tokens.get("superadmin")
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/auth/protected-route", headers=headers)
        assert response.status_code == 200

    @pytest.mark.performance
    def test_multiple_login_attempts_rate_limited(self, client, superadmin_credentials, enable_rate_limit_for_test):
        """Verifies rate limiting triggers 429.

        Requires enable_rate_limit_for_test fixture to override the global
        DISABLE_RATE_LIMIT=1 setting and enable rate-limiting for this specific test.
        """
        if os.getenv("CI") == "true" and os.getenv("SKIP_SLOW_TESTS") == "true":
            pytest.skip("Skipping rate limit test in CI")

        rate_limited = False
        for _ in range(25):
            response = client.post(
                "/auth/token",
                data={"username": superadmin_credentials["email"], "password": "wrong"}
            )
            if response.status_code == 429:
                rate_limited = True
                break

        assert rate_limited

    def test_login_case_insensitive_email(self, client, superadmin_credentials):
        """Test that email login is case-insensitive."""
        upper_email = superadmin_credentials["email"].upper()
        response = client.post(
            "/auth/token",
            data={
                "username": upper_email,
                "password": superadmin_credentials["password"]
            }
        )
        assert response.status_code == 200
