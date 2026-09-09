import pytest


@pytest.mark.models
class TestModelEndpoints:
    """Tests for the /models endpoints (AI model configuration management)."""

    def test_get_active_models_unauthenticated(self, client):
        """Active models list is public   no auth required."""
        response = client.get("/models/active")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_active_models_by_type(self, client):
        """Active models can be filtered by type."""
        for model_type in ["text", "image", "video"]:
            response = client.get(f"/models/active/{model_type}")
            assert response.status_code == 200
            assert isinstance(response.json(), list)

    def test_get_all_models_requires_auth(self, client):
        """Full model list requires Admin/SuperAdmin auth."""
        response = client.get("/models/")
        assert response.status_code in [401, 403]

    def test_get_all_models_as_superadmin(self, client, login_tokens):
        """SuperAdmin can retrieve the full model list."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.get("/models/", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_all_models_as_admin(self, client, login_tokens):
        """Admin can retrieve the full model list."""
        headers = {"Authorization": f"Bearer {login_tokens['admin']}"}
        response = client.get("/models/", headers=headers)
        assert response.status_code == 200

    def test_create_model_requires_superadmin(self, client, login_tokens):
        """Only SuperAdmin can add a new model configuration."""
        payload = {
            "name": "Test Model",
            "provider": "openai",
            "model_id": "gpt-test",
            "model_path": "gpt-test",
            "endpoint": "https://api.openai.com/v1",
            "type": "text",
            "is_active": False,
            "options": {}
        }
        # Admin should be forbidden
        admin_headers = {"Authorization": f"Bearer {login_tokens['admin']}"}
        response = client.post("/models/", json=payload, headers=admin_headers)
        assert response.status_code in [401, 403]

    def test_create_model_as_superadmin(self, client, login_tokens, mongo_access, doc_tracker):
        """SuperAdmin can create a model config; it is cleaned up after the test."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        payload = {
            "name": "CI Test Model",
            "provider": "test-provider",
            "model_id": "ci-test-model-001",
            "model_path": "ci-test-model-001",
            "endpoint": "https://api.test-provider.example/v1",
            "type": "text",
            "is_active": False,
            "options": {}
        }
        response = client.post("/models/", json=payload, headers=headers)
        assert response.status_code == 201
        data = response.json()
        assert "id" in data

        model_id = data["id"]
        doc_tracker.track("models_config", model_id)

    def test_create_model_invalid_payload(self, client, login_tokens):
        """Missing required fields return a 422 validation error."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        response = client.post("/models/", json={"name": "Incomplete"}, headers=headers)
        assert response.status_code == 422
