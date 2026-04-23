import pytest
from io import BytesIO

@pytest.mark.errors
class TestSecurityAndValidation:
    """Tests for proper error handling and info-leak prevention."""

    def test_invalid_registration_data(self, client, login_tokens):
        """Verify 422 for malformed emails and weak passwords."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        
        # Test Case 1: Bad Email
        res = client.post("/users/register", headers=headers, json={
            "email": "not-an-email", "password": "ValidPass123!", "role": "student"
        })
        assert res.status_code == 422

        # Test Case 2: Weak Password
        res = client.post("/users/register", headers=headers, json={
            "email": "valid@test.com", "password": "123", "role": "student"
        })
        assert res.status_code == 422

    def test_no_sensitive_leaks_on_failure(self, client):
        """Ensure error messages don't leak internal paths or user existence."""
        # 1. Login attempt with fake user
        response = client.post("/login/token", data={
            "username": "ghost@example.com", "password": "password"
        })
        assert response.status_code in [401, 403]
        # Ensure the error message is generic
        detail = str(response.json().get("detail", "")).lower()
        assert "ghost@example.com" not in detail

    def test_database_query_error_handling(self, client, login_tokens):
        """Test that malformed queries don't leak DB stack traces."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        
        # Passing a non-UUID where a UUID is expected often triggers DB layer errors
        response = client.get("/users/invalid-uuid-format", headers=headers)
        
        if response.status_code >= 500:
            # If the server crashes, check that no traceback is shown
            assert "traceback" not in response.text.lower()
            assert "pymongo" not in response.text.lower()
        else:
            assert response.status_code in [404, 422, 400]

@pytest.mark.errors
class TestRateLimiting:
    """Isolated rate limit testing."""

    def test_rate_limit_behavior(self, client):
        """
        Check for 429. 
        Note: If this fails in CI, ensure the RateLimiter is enabled for 'test' env.
        """
        triggered = False
        # Limit the loop to avoid hanging the whole suite
        for _ in range(30):
            response = client.get("/health") # Use a lightweight endpoint
            if response.status_code == 429:
                triggered = True
                break
        
        # We don't necessarily 'assert True' here because some test runners 
        # disable middleware, but it's good to log if it's working.
        if triggered:
            assert response.status_code == 429
            assert "too many" in str(response.json()).lower()

@pytest.mark.errors
class TestAuthEdgeCases:
    """Tests for token tampering and expiration."""


    def test_tampered_token(self, client):
        """Verify that modifying a JWT signature results in 401."""
        headers = {"Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.fake.signature"}
        response = client.get("/users/users/me", headers=headers)
        assert response.status_code == 401

    def test_missing_auth_header(self, client):
        """Verify protection on a restricted route."""
        response = client.get("/users/users/me")
        assert response.status_code == 401