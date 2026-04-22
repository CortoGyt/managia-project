import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch
from main import app

client = TestClient(app)

class Testpromptsendpoints:
    def test_create_prompt_requires_auth(self):
        """Test prompt creation requires authentication (401/403)."""
        model_id = "gpt-4o-mini"
        page = "test-page"
        data = {"user_prompt": "What is machine learning?"}
        resp = client.post(f"/prompts/create_prompt/{model_id}?page={page}", data=data)
        assert resp.status_code in [401, 403]

    def test_create_prompt_empty_content(self, client, login_tokens):
        """Test prompt creation with empty content fails."""
        # 1. Get the token from the fixture (Uses the 'test.superadmin@test.com' you created)
        token = login_tokens.get("superadmin")
        headers = {"Authorization": f"Bearer {token}"}
        
        # 2. Set up your original variables
        model_id = "gpt-4o-mini"
        page = "test-page"
        payload = {"user_prompt": ""} 
        
        # 3. Perform the request using the correct URL
        # Use 'json=' if your API expects a JSON body, 'data=' if it expects Form fields
        resp = client.post(
            f"/prompts/create_prompt/{model_id}?page={page}", 
            json=payload, 
            headers=headers
        )
        
        # 4. Assert the failure
        assert resp.status_code in [400, 422]

    def _get_auth_headers(self):
        login_resp = client.post("/login/token", data={"username": "test.superadmin@test.com", "password": "testtest"})
        assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
        token = login_resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def _create_prompt(self, headers=None):
        model_id = "gpt-4o-mini"
        page = "test-page"
        data = {"user_prompt": "quel est le diamètre de la terre au niveau de l'équateur et des pôles ?"}
        
        # MOCK : On simule la réponse de l'IA pour éviter de sortir sur le réseau
        mock_eden_res = {
            "result": "Environ 12 756 km.",
            "cost": 0.001,
            "provider": "openai"
        }

        with patch("app.connector.eden_client.EdenAIClient.call_factory_model", return_value=mock_eden_res):
            resp = client.post(f"/prompts/create_prompt/{model_id}?page={page}", data=data, headers=headers)
            assert resp.status_code == 201, f"Prompt creation failed: {resp.text}"
            return resp.json()

    def test_creation_prompts(self):
        headers = self._get_auth_headers()
        resp_json = self._create_prompt(headers=headers)
        # On vérifie que 'id' est présent (et non '_id')
        assert "id" in resp_json
        assert resp_json["user_prompt"] == "quel est le diamètre de la terre au niveau de l'équateur et des pôles ?"

    def test_get_all_prompts(self):
        headers = self._get_auth_headers()
        self._create_prompt(headers=headers)
        response = client.get("/prompts/list_prompt_user", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_prompt_id(self):
        headers = self._get_auth_headers()
        prompt = self._create_prompt(headers=headers)
        prompt_id = prompt["id"]
        response = client.get(f"/prompts/{prompt_id}", headers=headers)
        assert response.status_code == 200
        assert response.json()["id"] == prompt_id

    def test_update_prompt(self):
        headers = self._get_auth_headers()
        prompt = self._create_prompt(headers=headers)
        prompt_id = prompt["id"]
        update_data = {
            "user_prompt": "Updated question?", 
            "generated_response": "Updated answer."
        }
        response = client.put(f"/prompts/{prompt_id}", json=update_data, headers=headers)
        assert response.status_code == 200
        assert response.json()["user_prompt"] == update_data["user_prompt"]

    def test_delete_prompt(self):
        headers = self._get_auth_headers()
        prompt = self._create_prompt(headers=headers)
        prompt_id = prompt["id"]
        
        # Suppression
        response = client.delete(f"/prompts/{prompt_id}", headers=headers)
        assert response.status_code == 200
        assert response.json() == {"message": "Prompt successfully deleted"}
        
        # Vérification 404 après suppression
        verify = client.get(f"/prompts/{prompt_id}", headers=headers)
        assert verify.status_code == 404
        
        
