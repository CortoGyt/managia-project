import pytest
from unittest.mock import patch
import time

@pytest.mark.prompts
class TestPromptsEndpoints:
    """Tests for prompt lifecycle: creation, retrieval, and deletion."""

    def test_create_prompt_requires_auth(self, client):
        """Verify 401/403 when no token is provided."""
        model_id = "gpt-4o-mini"
        payload = {"user_prompt": "What is machine learning?"}
        
        # Test without headers (form data)
        resp = client.post(f"/prompts/create_prompt/{model_id}?page=test", data=payload)
        assert resp.status_code in [401, 403]

    def test_create_prompt_empty_content(self, client, login_tokens):
        """Verify validation error (422) for empty prompts."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        model_id = "gpt-4o-mini"
        
        # Sending empty string (form data)
        resp = client.post(
            f"/prompts/create_prompt/{model_id}?page=test", 
            data={"user_prompt": ""}, 
            headers=headers
        )
        assert resp.status_code in [400, 422]

    def test_prompt_lifecycle(self, client, login_tokens, doc_tracker):
        """
        Full CRUD cycle: Create -> Get -> Update -> Delete.
        Uses mocking to avoid external AI API calls.
        """
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        model_id = "gpt-4o-mini"
        
        mock_eden_res = {
            "result": "Mocked AI Response",
            "cost": 0.001,
            "provider": "openai"
        }

        # 1. CREATE
        with patch("app.connector.eden_client.EdenAIClient.call_factory_model", return_value=mock_eden_res):
            create_resp = client.post(
                f"/prompts/create_prompt/{model_id}?page=test", 
                data={"user_prompt": "Hello AI"}, 
                headers=headers
            )
            assert create_resp.status_code == 201
            prompt_data = create_resp.json()
            prompt_id = prompt_data["id"]
            
            # Track for cleanup in case test fails halfway
            doc_tracker.suivre("prompts", prompt_id)

        # --- QUICK FIX FOR CI ---
        # MongoDB in Docker (GitHub Actions) can sometimes have a slight delay 
        # between writing and the document being available for search.
        time.sleep(0.5) 
        # ------------------------

        # 2. READ (Single)
        get_resp = client.get(f"/prompts/{prompt_id}", headers=headers)
        
        # Debugging print in case it still fails in CI logs
        if get_resp.status_code == 404:
            print(f"\nDEBUG: Prompt {prompt_id} not found immediately after creation.")
            
        assert get_resp.status_code == 200
        assert get_resp.json()["user_prompt"] == "Hello AI"

        # 3. UPDATE
        update_payload = {
            "user_prompt": "Updated Prompt",
            "generated_response": "Manual Answer"
        }
        put_resp = client.put(f"/prompts/{prompt_id}", json=update_payload, headers=headers)
        assert put_resp.status_code == 200
        assert put_resp.json()["user_prompt"] == "Updated Prompt"

        # 4. DELETE
        del_resp = client.delete(f"/prompts/{prompt_id}", headers=headers)
        assert del_resp.status_code == 200
        
        # 5. VERIFY 404
        verify_resp = client.get(f"/prompts/{prompt_id}", headers=headers)
        assert verify_resp.status_code == 404

    def test_list_user_prompts(self, client, login_tokens):
        """Verify the listing endpoint returns a list."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        
        response = client.get("/prompts/list_prompt_user", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)