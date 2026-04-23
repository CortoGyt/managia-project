import pytest
from unittest.mock import AsyncMock

@pytest.mark.prompts
class TestPromptComparisons:
    """Tests for model comparison and prompt storage."""

    # --- MOCK FIXTURES ---

    @pytest.fixture(autouse=True)
    def mock_ai_responses(self, monkeypatch):
        """Intercepts AI calls to prevent external API requests and costs."""
        
        # We use AsyncMock to ensure 'await' works correctly in the app code
        mock_call = AsyncMock(return_value={
            "generated_response": "Mock response for testing",
            "cost": 0.0005,
            "status": "success"
        })
        
        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.call_factory_model", 
            mock_call
        )

        async def mock_create(instance, model_id): # Added instance for class patching
            mock_obj = type("MockModel", (), {"model": model_id})()
            return mock_obj

        monkeypatch.setattr(
            "app.factory.domain.factory.ai_model_factory.AIModelFactory.create", 
            mock_create
        )

    # --- HELPER FIXTURES ---

    @pytest.fixture
    def comparison_id(self, client, login_tokens, doc_tracker):
        """Creates a comparison and tracks it for cleanup."""
        # FIXED: Changed ) to }
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        params = {
            "model_id_1": "gpt-4o-mini",
            "model_id_2": "gemini-2.0-flash",
            "page": "pytest_cleanup_page"
        }
        form_data = {"user_prompt": "Cleanup test prompt"}

        response = client.post("/prompts/compare", params=params, data=form_data, headers=headers)
        res_json = response.json()

        if "comparison_id" in res_json:
            doc_tracker.suivre("prompt_db", res_json["comparison_id"])

        return res_json.get("comparison_id")

    # --- TEST CASES ---

    def test_create_comparison(self, client, login_tokens, doc_tracker):
        """Verify comparison creation returns 201 and expected mock data."""
        # FIXED: Changed ) to }
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        params = {
            "model_id_1": "gpt-4o-mini",
            "model_id_2": "gemini-2.0-flash",
            "page": "test_page"
        }
        data = {"user_prompt": "What is 2+2?"}

        response = client.post("/prompts/compare", params=params, data=data, headers=headers)

        assert response.status_code == 201
        res = response.json()
        assert "comparison_id" in res
        assert len(res["responses"]) == 2
        assert "Mock response" in res["responses"][0]["generated_response"]

        doc_tracker.suivre("prompt_db", res["comparison_id"])

    def test_get_comparison_not_found(self, client, login_tokens):
        """Verify 404 for non-existent UUID."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        fake_id = "00000000-0000-0000-0000-000000000000"
        
        response = client.get(f"/prompts/comparisons/{fake_id}", headers=headers)
        assert response.status_code == 404

    def test_list_comparisons_user(self, client, login_tokens, comparison_id):
        """Verify the list contains the comparison we just created."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        
        response = client.get("/prompts/list_comparisons_user", headers=headers)
        
        assert response.status_code == 200
        comparisons = response.json()
        assert isinstance(comparisons, list)
        assert any(c["comparison_id"] == comparison_id for c in comparisons)

    def test_comparison_fields_integrity(self, client, login_tokens, comparison_id):
        """Check for mandatory fields in the schema."""
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        
        response = client.get(f"/prompts/comparisons/{comparison_id}", headers=headers)
        res = response.json()
        
        expected = ["comparison_id", "user_prompt", "responses", "total_cost"]
        for field in expected:
            assert field in res