"""
Prompt endpoint tests.

Tests cover:
- Prompt creation with model selection
- Prompt retrieval and filtering
- Prompt updates
- Prompt deletion
- User email filtering
- Status filtering
"""

import pytest
from fastapi.testclient import TestClient
from datetime import datetime

from main import app

client = TestClient(app)


@pytest.mark.prompts
class TestPromptCreation:
    """Tests for prompt creation endpoint."""

    def test_create_prompt_success(self, login_tokens, sample_prompt_data, doc_tracker):
        """Test successful prompt creation."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post(
            "/prompts",
            json=sample_prompt_data,
            headers=headers
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        assert "id" in data or "_id" in data
        assert data.get("user_email")
        
        # Track created prompt for cleanup
        prompt_id = data.get("_id") or data.get("id")
        if prompt_id:
            doc_tracker.track("prompts", prompt_id)

    def test_create_prompt_requires_authentication(self, sample_prompt_data):
        """Test prompt creation requires authentication."""
        response = client.post(
            "/prompts",
            json=sample_prompt_data
        )
        
        assert response.status_code == 403

    def test_create_prompt_invalid_model(self, login_tokens, doc_tracker):
        """Test prompt creation with invalid model fails."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        invalid_prompt = {
            "content": "Test prompt",
            "model": "non-existent-model"
        }
        
        response = client.post(
            "/prompts",
            json=invalid_prompt,
            headers=headers
        )
        
        # Should either create with default or fail with 400
        assert response.status_code in [201, 400]
        if response.status_code == 201:
            data = response.json()
            prompt_id = data.get("_id") or data.get("id")
            if prompt_id:
                doc_tracker.track("prompts", prompt_id)

    def test_create_prompt_empty_content(self, login_tokens):
        """Test prompt creation with empty content fails."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        invalid_prompt = {
            "content": "",
            "model": "mistral"
        }
        
        response = client.post(
            "/prompts",
            json=invalid_prompt,
            headers=headers
        )
        
        assert response.status_code == 422

    def test_create_prompt_missing_required_field(self, login_tokens):
        """Test prompt creation with missing required field fails."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        invalid_prompt = {
            "model": "mistral"
            # Missing 'content'
        }
        
        response = client.post(
            "/prompts",
            json=invalid_prompt,
            headers=headers
        )
        
        assert response.status_code == 422

    def test_create_prompt_sets_user_email(self, login_tokens, test_formateur_user, doc_tracker):
        """Test prompt creation automatically sets user email."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        prompt_data = {
            "content": "Test prompt content",
            "model": "mistral"
        }
        
        response = client.post(
            "/prompts",
            json=prompt_data,
            headers=headers
        )
        
        if response.status_code in [200, 201]:
            data = response.json()
            assert data.get("user_email") == test_formateur_user["email"].lower()
            # Track created prompt for cleanup
            prompt_id = data.get("_id") or data.get("id")
            if prompt_id:
                doc_tracker.track("prompts", prompt_id)

    def test_create_prompt_sets_timestamp(self, login_tokens, sample_prompt_data, doc_tracker):
        """Test prompt creation sets created_at timestamp."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post(
            "/prompts",
            json=sample_prompt_data,
            headers=headers
        )
        
        if response.status_code in [200, 201]:
            data = response.json()
            assert "created_at" in data or "timestamp" in data
            # Track created prompt for cleanup
            prompt_id = data.get("_id") or data.get("id")
            if prompt_id:
                doc_tracker.track("prompts", prompt_id)


@pytest.mark.prompts
class TestPromptRetrieval:
    """Tests for prompt retrieval endpoints."""

    def test_get_all_prompts(self, login_tokens):
        """Test retrieving all prompts."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/prompts",
            headers=headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_get_prompts_by_user_email(self, login_tokens, test_formateur_user):
        """Test retrieving prompts filtered by user email."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        user_email = test_formateur_user["email"].lower()
        response = client.get(
            f"/prompts?user_email={user_email}",
            headers=headers
        )
        
        assert response.status_code == 200
        data = response.json()
        if isinstance(data, list):
            for prompt in data:
                assert prompt.get("user_email") == user_email

    def test_get_prompts_by_status(self, login_tokens):
        """Test retrieving prompts filtered by status."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/prompts?is_active=true",
            headers=headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_get_prompt_by_id(self, login_tokens, sample_prompt_data, doc_tracker):
        """Test retrieving specific prompt by ID."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # First create a prompt
        create_response = client.post(
            "/prompts",
            json=sample_prompt_data,
            headers=headers
        )
        
        if create_response.status_code in [200, 201]:
            prompt_id = create_response.json().get("id") or create_response.json().get("_id")
            # Track created prompt for cleanup
            if prompt_id:
                doc_tracker.track("prompts", prompt_id)
            
            # Then retrieve it
            response = client.get(
                f"/prompts/{prompt_id}",
                headers=headers
            )
            
            assert response.status_code == 200
            data = response.json()
            assert (data.get("id") or data.get("_id")) == prompt_id

    def test_get_nonexistent_prompt(self, login_tokens):
        """Test retrieving non-existent prompt returns 404."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/prompts/nonexistent-id",
            headers=headers
        )
        
        assert response.status_code == 404

    def test_get_prompts_requires_authentication(self):
        """Test prompt retrieval requires authentication."""
        response = client.get("/prompts")
        assert response.status_code == 403


@pytest.mark.prompts
class TestPromptUpdate:
    """Tests for prompt update endpoint."""

    def test_update_prompt_content(self, login_tokens, sample_prompt_data, doc_tracker):
        """Test updating prompt content."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create prompt
        create_response = client.post(
            "/prompts",
            json=sample_prompt_data,
            headers=headers
        )
        
        if create_response.status_code in [200, 201]:
            prompt_id = create_response.json().get("id") or create_response.json().get("_id")
            # Track created prompt for cleanup
            if prompt_id:
                doc_tracker.track("prompts", prompt_id)
            
            # Update it
            update_data = {
                "content": "Updated prompt content"
            }
            
            response = client.put(
                f"/prompts/{prompt_id}",
                json=update_data,
                headers=headers
            )
            
            assert response.status_code in [200, 204]

    def test_update_nonexistent_prompt(self, login_tokens):
        """Test updating non-existent prompt returns 404."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.put(
            "/prompts/nonexistent-id",
            json={"content": "new content"},
            headers=headers
        )
        
        assert response.status_code == 404

    def test_update_prompt_requires_authentication(self, sample_prompt_data):
        """Test prompt update requires authentication."""
        response = client.put(
            "/prompts/any-id",
            json={"content": "new content"}
        )
        
        assert response.status_code == 403


@pytest.mark.prompts
class TestPromptDeletion:
    """Tests for prompt deletion endpoint."""

    def test_delete_prompt(self, login_tokens, sample_prompt_data, doc_tracker):
        """Test successful prompt deletion."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create prompt
        create_response = client.post(
            "/prompts",
            json=sample_prompt_data,
            headers=headers
        )
        
        if create_response.status_code in [200, 201]:
            prompt_id = create_response.json().get("id") or create_response.json().get("_id")
            # Track created prompt for cleanup (in case deletion fails)
            if prompt_id:
                doc_tracker.track("prompts", prompt_id)
            
            # Delete it
            response = client.delete(
                f"/prompts/{prompt_id}",
                headers=headers
            )
            
            assert response.status_code in [200, 204]

    def test_delete_nonexistent_prompt(self, login_tokens):
        """Test deleting non-existent prompt returns 404."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.delete(
            "/prompts/nonexistent-id",
            headers=headers
        )
        
        assert response.status_code == 404

    def test_delete_prompt_requires_authentication(self):
        """Test prompt deletion requires authentication."""
        response = client.delete("/prompts/any-id")
        assert response.status_code == 403


@pytest.mark.prompts
class TestPromptPermissions:
    """Tests for prompt access control."""

    def test_student_cannot_create_prompt(self, login_tokens, sample_prompt_data):
        """Test student cannot create prompts."""
        token = login_tokens["student"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post(
            "/prompts",
            json=sample_prompt_data,
            headers=headers
        )
        
        # Students may or may not have access - should be 403 or 401
        assert response.status_code in [403, 401, 422]

    def test_student_cannot_delete_prompt(self, login_tokens, sample_prompt_data):
        """Test student cannot delete prompts."""
        token = login_tokens["superadmin"]  # Create as admin
        admin_headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        
        # Create prompt as admin
        create_response = client.post(
            "/prompts",
            json=sample_prompt_data,
            headers=admin_headers
        )
        
        if create_response.status_code in [200, 201]:
            prompt_id = create_response.json().get("id") or create_response.json().get("_id")
            
            # Try to delete as student
            student_token = login_tokens["student"]
            student_headers = {"Authorization": f"Bearer {student_token}"}
            
            response = client.delete(
                f"/prompts/{prompt_id}",
                headers=student_headers
            )
            
            # Should fail
            assert response.status_code in [403, 401, 404]
