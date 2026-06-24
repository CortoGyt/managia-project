import pytest
from unittest.mock import AsyncMock, patch

@pytest.mark.prompts
class TestPromptComparisons:
    """Tests for model comparison and prompt storage."""

    # --- MOCK FIXTURES ---

    @pytest.fixture(autouse=True)
    def mock_ai_responses(self, monkeypatch):
        """Intercepts AI calls to prevent external API requests and costs.

        Mocks edenai_post_with_retry at the module level to catch all HTTP calls
        to EdenAI before they happen, preventing real API requests and credit usage.
        """

        # Mock the edenai_post_with_retry function at the module level
        # This catches the actual HTTP call that happens inside call_factory_model
        mock_response = type('MockResponse', (), {
            'status_code': 200,
            'json': lambda self: {
                "openai": {
                    "generated_text": "Mock response from OpenAI",
                    "status": "success",
                    "usage": {"total_tokens": 10},
                    "cost": 0.0005
                },
                "google": {
                    "generated_text": "Mock response from Google",
                    "status": "success",
                    "cost": 0.0003
                },
                "mistral": {
                    "generated_text": "Mock response from Mistral",
                    "status": "success",
                    "cost": 0.0002
                }
            }
        })()

        async def mock_edenai_post(*args, **kwargs):
            return mock_response

        monkeypatch.setattr(
            "fastApiProject.app.connector.eden_client.edenai_post_with_retry",
            mock_edenai_post
        )

    # --- HELPER FIXTURES ---

    @pytest.fixture
    def comparison_id(self, client, superadmin_headers, doc_tracker, mock_ai_responses):
        """Creates a comparison and tracks it for cleanup.

        The mock_ai_responses fixture ensures EdenAI calls are mocked before
        this fixture runs, preventing real API calls during setup.
        """
        params = {
            "model_id_1": "gpt-4o-mini",
            "model_id_2": "mistral-small",
            "page": "pytest_cleanup_page"
        }
        form_data = {"user_prompt": "Cleanup test prompt"}

        response = client.post("/prompts/compare", params=params, data=form_data, headers=superadmin_headers)
        res_json = response.json()

        if "comparison_id" in res_json:
            doc_tracker.track("prompt", res_json["comparison_id"])

        return res_json.get("comparison_id")

    # --- TEST CASES ---

    def test_create_comparison(self, client, superadmin_headers, doc_tracker, mock_ai_responses):
        """Verify comparison creation returns 201 and expected mock data."""
        params = {
            "model_id_1": "gpt-4o-mini",
            "model_id_2": "mistral-small",
            "page": "test_page"
        }
        data = {"user_prompt": "What is 2+2?"}

        response = client.post("/prompts/compare", params=params, data=data, headers=superadmin_headers)

        assert response.status_code == 201
        res = response.json()
        assert "comparison_id" in res
        assert len(res["responses"]) == 2
        # Verify at least one response contains mocked text (not empty)
        assert any("Mock response" in str(r.get("generated_response", "")) for r in res["responses"])

        doc_tracker.track("prompt", res["comparison_id"])

    def test_get_comparison_not_found(self, client, superadmin_headers):
        """Verify 404 for non-existent UUID."""
        fake_id = "00000000-0000-0000-0000-000000000000"

        response = client.get(f"/prompts/comparisons/{fake_id}", headers=superadmin_headers)
        assert response.status_code == 404

    def test_list_comparisons_user(self, client, superadmin_headers, comparison_id, mock_ai_responses):
        """Verify the list contains the comparison we just created."""
        response = client.get("/prompts/list_comparisons_user", headers=superadmin_headers)

        assert response.status_code == 200
        comparisons = response.json()
        assert isinstance(comparisons, list)
        assert any(c["comparison_id"] == comparison_id for c in comparisons)

    def test_comparison_fields_integrity(self, client, superadmin_headers, comparison_id, mock_ai_responses):
        """Check for mandatory fields in the schema."""
        response = client.get(f"/prompts/comparisons/{comparison_id}", headers=superadmin_headers)
        res = response.json()

        expected = ["comparison_id", "user_prompt", "responses", "total_cost"]
        for field in expected:
            assert field in res
