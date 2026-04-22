import pytest
import time
from main import app
import os

@pytest.mark.auth
class TestLoginEndpoints:
    """Tests for the /login endpoints."""

    def test_login_success_with_valid_credentials(self, client, test_superadmin_user):
        """Test successful login with valid credentials (from fixture)."""
        response = client.post(
            "/login/token",
            data={
                "username": test_superadmin_user["email"],
                "password": "testtest"
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_login_fails_with_invalid_password(self, client, test_superadmin_user):
        """Test login fails with incorrect password."""
        response = client.post(
            "/login/token",
            data={
                "username": test_superadmin_user["email"],
                "password": "WrongPassword123!"
            }
        )
        assert response.status_code == 401

    def test_login_fails_with_non_existent_user(self, client):
        """Test login fails with non-existent email."""
        response = client.post(
            "/login/token",
            data={
                "username": "nonexistent@test.com",
                "password": "testtest"
            }
        )
        assert response.status_code == 401

    def test_login_fails_with_unconfigured_account(self, client, mongo_access, doc_tracker):
        """Test login fails for unconfigured user account."""
        email = "unconfigured@test.com"
        user_data = {
            "email": email,
            "hashed_password": "hashed_stuff", # simplified
            "is_active": True,
            "is_configured": False,
            "roles": ["Admin"]
        }
        result = mongo_access.users_collection.replace_one({"email": email}, user_data, upsert=True)
        if result.upserted_id: doc_tracker.track("users", result.upserted_id)
        
        response = client.post("/login/token", data={"username": email, "password": "any"})
        assert response.status_code == 401

    def test_logout_clears_cookie(self, client, login_tokens):
        """Test that logout endpoint clears the auth."""
        token = login_tokens.get("superadmin")
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/login/logout", headers=headers)
        
        assert response.status_code == 200
        assert response.json()["message"] == "Logged out successfully"

    def test_protected_route_with_valid_token(self, client, login_tokens):
        """Test access with valid token from session-fixture."""
        token = login_tokens.get("superadmin")
        headers = {"Authorization": f"Bearer {token}"}
        response = client.get("/login/protected-route", headers=headers)
        assert response.status_code == 200

    @pytest.mark.performance
    def test_multiple_login_attempts_rate_limited(self, client, test_superadmin_user):
        """
        WARNING: This test adds 65 seconds to CI. 
        Only run if rate limiting logic has changed.
        """
        # Skip this test in CI if it's too slow
        if os.getenv("CI") == "true" and os.getenv("SKIP_SLOW_TESTS") == "true":
            pytest.skip("Skipping rate limit test in CI to save time")

        rate_limited = False
        for i in range(25):
            response = client.post(
                "/login/token",
                data={"username": test_superadmin_user["email"], "password": "wrong"}
            )
            if response.status_code == 429:
                rate_limited = True
                break
        
        assert rate_limited
        time.sleep(65) # Required to let the bucket refill for other tests

    def test_login_case_insensitive_email(self, client, test_superadmin_user):
        """Test that email login is case-insensitive (e.g., TEST.SUPERADMIN@test.com)."""
        upper_email = test_superadmin_user["email"].upper()
        response = client.post(
            "/login/token",
            data={"username": upper_email, "password": "testtest"}
        )
        # We expect 200 if your system normalizes emails
        assert response.status_code == 200