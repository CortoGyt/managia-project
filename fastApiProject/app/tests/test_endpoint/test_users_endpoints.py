import pytest
from datetime import datetime, timezone

@pytest.mark.users
class TestUserLifecycle:
    """Comprehensive tests for User creation, RBAC, and cleanup."""

    def test_create_user_success(self, client, login_tokens, doc_tracker):
        """Test that a Superadmin can create a new user."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        unique_email = f"test_user_{int(datetime.now().timestamp())}@example.com"
        
        user_data = {
            "email": unique_email,
            "hashed_password": "SecurePassword123!",
            "roles": ["Formé"]
        }
        
        response = client.post("/users/management/create", json=user_data, headers=headers)
        
        assert response.status_code in [200, 201]
        data = response.json()
        
        # Track the ID for automatic cleanup
        user_id = data.get("id") or data.get("_id")
        doc_tracker.track("users", user_id)
        assert data["email"] == unique_email

    def test_rbac_restrictions(self, client, login_tokens):
        """Verify that Students and Trainers cannot create users."""
        user_data = {"email": "illegal@example.com", "roles": ["Admin"]}
        
        for role in ["student", "formateur"]:
            headers = {"Authorization": f"Bearer {login_tokens[role]}"}
            response = client.post("/users/management/create", json=user_data, headers=headers)
            # Expecting Forbidden (403) or Unauthorized (401)
            assert response.status_code in [401, 403], f"Role {role} should not be able to create users"

    def test_get_user_by_email(self, client, login_tokens, test_superadmin_user):
        """Verify we can retrieve a specific user profile."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        email = test_superadmin_user["email"]
        
        response = client.get(f"/users/management/user/{email}", headers=headers)
        assert response.status_code == 200
        assert response.json()["email"] == email

    def test_update_user_flow(self, client, login_tokens, test_superadmin_user):
        """Test updating user roles and handle common API limitations."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        email = test_superadmin_user["email"]
        
        update_payload = {"roles": ["Admin", "Formateur"]}
        response = client.put(f"/users/management/update/{email}", json=update_payload, headers=headers)
        
        # Some APIs return 204 No Content on update, others 200 OK with the object
        assert response.status_code in [200, 204]

    def test_delete_user(self, client, login_tokens, mongo_access, doc_tracker):
        """Manually inject a user and test the deletion endpoint."""
        # 1. Inject directly into DB for a clean test
        email = f"delete_me_{int(datetime.now().timestamp())}@test.com"
        result = mongo_access.users_collection.insert_one({
            "email": email,
            "roles": ["Formé"],
            "is_active": True
        })
        doc_tracker.track("users", result.inserted_id)

        # 2. Call Delete
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.delete(f"/users/management/delete/{email}", headers=headers)
        
        assert response.status_code in [200, 204]
        
        # 3. Verify 404
        verify = client.get(f"/users/management/user/{email}", headers=headers)
        assert verify.status_code == 404

    def test_create_user_invalid_email(self, client, login_tokens):
        """Test Pydantic validation for email formats."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        bad_data = {"email": "not-an-email", "roles": ["Formé"]}
        
        response = client.post("/users/management/create", json=bad_data, headers=headers)
        assert response.status_code == 422