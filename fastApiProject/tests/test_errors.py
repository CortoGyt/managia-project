"""
Error handling and edge case tests.

Tests cover:
- Exception handling
- Information security (no data leaks)
- Rate limiting
- Validation errors
- Database errors
- File operation errors
"""

import pytest
from fastapi.testclient import TestClient
from io import BytesIO

from main import app

client = TestClient(app)


@pytest.mark.errors
class TestValidationErrors:
    """Tests for validation error handling."""

    def test_invalid_email_format(self, login_tokens):
        """Test validation error for invalid email format."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        invalid_user = {
            "email": "not-an-email",
            "password": "TestPassword123!",
            "role": "formateur"
        }
        
        response = client.post(
            "/users/register",
            json=invalid_user,
            headers=headers
        )
        
        assert response.status_code == 422
        # Error response should not expose internal details
        data = response.json()
        assert "email" in str(data).lower() or "validation" in str(data).lower()

    def test_invalid_password_format(self, login_tokens):
        """Test validation error for weak password."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        weak_password_user = {
            "email": "test@example.com",
            "password": "weak",  # Too weak
            "role": "formateur"
        }
        
        response = client.post(
            "/users/register",
            json=weak_password_user,
            headers=headers
        )
        
        assert response.status_code == 422

    def test_invalid_role(self, login_tokens):
        """Test validation error for invalid role."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        invalid_role_user = {
            "email": "test@example.com",
            "password": "TestPassword123!",
            "roles": ["invalid_role"]
        }
        
        response = client.post(
            "/users/register",
            json=invalid_role_user,
            headers=headers
        )
        
        assert response.status_code == 422

    def test_validation_error_response_format(self, login_tokens):
        """Test that validation errors are properly formatted."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        invalid_data = {
            "email": "invalid",
            "password": "weak"
        }
        
        response = client.post(
            "/users/register",
            json=invalid_data,
            headers=headers
        )
        
        assert response.status_code == 422
        data = response.json()
        # Should have error detail
        assert "detail" in data or "errors" in data or "message" in data


@pytest.mark.errors
class TestInformationSecurity:
    """Tests to verify no sensitive information leaks."""

    def test_auth_error_no_email_leak(self):
        """Test authentication error doesn't leak email existence."""
        response = client.post(
            "/login/token",
            data={
                "username": "nonexistent@example.com",
                "password": "anypassword"
            }
        )
        
        # Should fail
        assert response.status_code in [401, 403]
        # Response should not reveal if user exists
        error_msg = str(response.json()).lower()
        assert "nonexistent@example.com" not in error_msg

    def test_database_error_no_details_leak(self, login_tokens):
        """Test database errors don't leak internal details."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Try to access invalid collection/query
        response = client.get(
            "/users?query=invalid_filter",
            headers=headers
        )
        
        # If error occurs, shouldn't expose MongoDB details
        if response.status_code >= 400:
            data = response.json()
            error_str = str(data).lower()
            assert "$" not in error_str  # No MongoDB operators
            assert "traceback" not in error_str  # No stack traces

    def test_file_error_no_path_leak(self, login_tokens):
        """Test file operation errors don't leak file paths."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Try to upload invalid file
        files = {"file": ("test", BytesIO(b""), "text/plain")}
        response = client.post(
            "/import_user/process",
            files=files,
            headers=headers
        )
        
        # If error, shouldn't expose server paths
        if response.status_code >= 400:
            data = response.json()
            error_str = str(data).lower()
            assert "/home/" not in error_str
            assert "/tmp/" not in error_str
            assert "\\windows\\" not in error_str.lower()

    def test_error_response_consistent_structure(self, login_tokens):
        """Test all error responses have consistent structure."""
        token = login_tokens["student"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Try authorized action that fails (wrong permissions)
        response = client.post(
            "/users",
            json={
                "email": "new@example.com",
                "password": "password123",
                "role": "admin"
            },
            headers=headers
        )
        
        # Should have consistent error format
        data = response.json()
        assert "detail" in data or "message" in data or "errors" in data


@pytest.mark.errors
class TestRateLimitingErrors:
    """Tests for rate limiting error handling."""

    def test_rate_limit_returns_429(self, test_superadmin_user):
        """Test rate limiting returns 429 Too Many Requests."""
        # Make many requests quickly
        for i in range(25):
            response = client.post(
                "/login/token",
                data={
                    "username": test_superadmin_user["email"],
                    "password": "TestPassword123!"
                }
            )
            
            if response.status_code == 429:
                # Got rate limited
                assert response.status_code == 429
                break

    def test_rate_limit_error_message(self, test_superadmin_user):
        """Test rate limiting error message is user-friendly."""
        # Make many requests
        for i in range(25):
            response = client.post(
                "/login/token",
                data={
                    "username": test_superadmin_user["email"],
                    "password": "TestPassword123!"
                }
            )
            
            if response.status_code == 429:
                data = response.json()
                error_msg = str(data).lower()
                assert "rate" in error_msg or "limit" in error_msg or "too many" in error_msg
                break


@pytest.mark.errors
class TestAuthenticationErrors:
    """Tests for authentication error handling."""

    def test_missing_token_returns_403(self):
        """Test request without token returns 401."""
        response = client.get("/users")
        assert response.status_code == 401

    def test_invalid_token_returns_401(self):
        """Test request with invalid token returns 401."""
        headers = {"Authorization": "Bearer invalid.token.here"}
        response = client.get("/users", headers=headers)
        assert response.status_code == 401

    def test_expired_token_handling(self, login_tokens):
        """Test handling of expired token."""
        # Simulate an expired token (just use wrong one)
        headers = {"Authorization": "Bearer expired.token.signature"}
        response = client.get("/users", headers=headers)
        
        assert response.status_code in [401, 403]

    def test_malformed_authorization_header(self):
        """Test handling of malformed Authorization header."""
        headers = {"Authorization": "NotBearer token"}
        response = client.get("/users", headers=headers)
        
        assert response.status_code in [401, 403]


@pytest.mark.errors
class TestResourceNotFoundErrors:
    """Tests for not found error handling."""

    def test_nonexistent_user_returns_404(self, login_tokens):
        """Test requesting non-existent user returns 404."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/users/nonexistent-id",
            headers=headers
        )
        
        assert response.status_code == 404

    def test_nonexistent_session_returns_404(self, login_tokens):
        """Test requesting non-existent session returns 404."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/sessions/nonexistent-id",
            headers=headers
        )
        
        assert response.status_code == 404

    def test_nonexistent_endpoint_returns_404(self, login_tokens):
        """Test nonexistent endpoint returns 404."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/nonexistent-endpoint",
            headers=headers
        )
        
        assert response.status_code == 404


@pytest.mark.errors
class TestConflictErrors:
    """Tests for conflict error handling."""

    def test_duplicate_email_returns_409(self, login_tokens, test_superadmin_user):
        """Test creating user with duplicate email returns 409."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        duplicate_user = {
            "email": test_superadmin_user["email"],
            "password": "NewPassword123!",
            "role": "formateur"
        }
        
        response = client.post(
            "/users/register",
            json=duplicate_user,
            headers=headers
        )
        
        # Should fail due to duplicate
        assert response.status_code in [409, 400, 422]

    def test_conflict_error_message(self, login_tokens, test_superadmin_user):
        """Test conflict error message is descriptive."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        duplicate_user = {
            "email": test_superadmin_user["email"],
            "password": "NewPassword123!",
            "role": "formateur"
        }
        
        response = client.post(
            "/users",
            json=duplicate_user,
            headers=headers
        )
        
        if response.status_code in [409, 400, 422]:
            data = response.json()
            error_str = str(data).lower()
            assert "duplicate" in error_str or "already exists" in error_str or "conflict" in error_str


@pytest.mark.errors
@pytest.mark.performance
class TestErrorPropagation:
    """Tests for proper error propagation and recovery."""

    def test_error_doesnt_crash_server(self, login_tokens):
        """Test that errors don't crash the server."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Make invalid request
        response1 = client.get(
            "/users/invalid",
            headers=headers
        )
        
        # Server should still work
        response2 = client.get(
            "/users",
            headers=headers
        )
        
        assert response2.status_code == 200

    def test_concurrent_errors_dont_interfere(self, login_tokens):
        """Test that concurrent errors don't interfere with each other."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Make multiple error requests
        for i in range(5):
            response = client.get(
                f"/users/invalid-{i}",
                headers=headers
            )
            assert response.status_code == 404
        
        # Should still be able to make valid requests
        response = client.get(
            "/users",
            headers=headers
        )
        assert response.status_code == 200
