"""
Integration tests for password validation error messages in authentication endpoints.
Tests that proper error messages are returned when password doesn't meet requirements.
"""

import pytest
from bson import ObjectId
from fastApiProject.app.core.security import hash_password
from fastApiProject.app.crud.users_crud import UserCRUD


class TestPasswordValidationErrors:
    """Test password validation error messages are properly returned."""

    def test_finalize_signup_weak_password_no_uppercase(self, client):
        """
        Verify that finalize-signup returns validation error when password has no uppercase.
        """
        # Password: test123 (missing uppercase)
        response = client.post(
            "/auth/finalize-signup",
            json={
                "token": "dummy_token",
                "password": "test123"  # pragma: allowlist secret
            }
        )

        # Should fail with 422 (validation error) or 400 (bad request)
        assert response.status_code in [400, 422], f"Expected 400 or 422, got {response.status_code}"
        data = response.json()
        assert "detail" in data
        assert "majuscule" in data["detail"].lower() or "uppercase" in data["detail"].lower(), \
            f"Error message should mention uppercase requirement: {data['detail']}"

    def test_finalize_signup_weak_password_too_short(self, client):
        """
        Verify that finalize-signup returns validation error when password too short.
        """
        # Password: Abc1 (only 4 characters)
        response = client.post(
            "/auth/finalize-signup",
            json={
                "token": "dummy_token",
                "password": "Abc1"  # pragma: allowlist secret
            }
        )

        assert response.status_code in [400, 422]
        data = response.json()
        assert "detail" in data
        assert "6" in data["detail"], \
            f"Error message should mention minimum 6 characters: {data['detail']}"

    def test_finalize_signup_weak_password_no_digit(self, client):
        """
        Verify that finalize-signup returns validation error when password has no digit.
        """
        # Password: AbcDefg (no digits)
        response = client.post(
            "/auth/finalize-signup",
            json={
                "token": "dummy_token",
                "password": "AbcDefg"  # pragma: allowlist secret
            }
        )

        assert response.status_code in [400, 422]
        data = response.json()
        assert "detail" in data
        assert "chiffre" in data["detail"].lower() or "digit" in data["detail"].lower(), \
            f"Error message should mention digit requirement: {data['detail']}"

    def test_finalize_signup_valid_password_then_invalid_token(self, client):
        """
        Verify that valid passwords pass validation but fail on invalid token.
        This tests that password validation happens BEFORE token validation.
        """
        # Password: ValidPass123 (meets all requirements)
        response = client.post(
            "/auth/finalize-signup",
            json={
                "token": "invalid_token_xyz",
                "password": "ValidPass123"  # pragma: allowlist secret
            }
        )

        # Should fail due to invalid token, NOT password validation
        # Error message should be about token, not password
        assert response.status_code in [400, 401]
        data = response.json()
        assert "detail" in data
        # Check the error is about token/activation, not password requirements
        error_lower = data["detail"].lower()
        assert "invalid" in error_lower or "expiré" in error_lower or "expired" in error_lower, \
            f"Error should be about token, got: {data['detail']}"

    def test_finalize_signup_strong_password_format(self, client):
        """
        Verify that a properly formatted password passes validation.
        """
        # Password: StrongPassword123 (meets all requirements)
        response = client.post(
            "/auth/finalize-signup",
            json={
                "token": "dummy_token",
                "password": "StrongPassword123"  # pragma: allowlist secret
            }
        )

        # Should fail due to invalid token, NOT password validation error (422/validation)
        # If it returns 422, that's a password validation error we don't want
        assert response.status_code != 422, \
            f"Strong password should not trigger validation error (422). Got: {response.status_code}, {response.json()}"

        # Should be 400 (bad request) due to invalid token instead
        data = response.json()
        assert "detail" in data
        error_lower = data["detail"].lower()
        assert "invalid" in error_lower or "expiré" in error_lower or "expired" in error_lower or "token" in error_lower, \
            f"Error should be about token validation, not password: {data['detail']}"
