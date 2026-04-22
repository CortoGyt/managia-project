import pytest
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient
from main import app
from app.connector.connectorBDD import MongoAccess

client = TestClient(app)
db = MongoAccess()

# --- MOCK FIXTURES ---

@pytest.fixture(autouse=True)
def mock_eden_ai(monkeypatch):
    """Intercepts EdenAI external calls to prevent 'unreachable' errors."""
    async def mock_call(self, model_instance, user_prompt):
        return {
            "generated_response": f"Mock response for {model_instance.model}",
            "cost": 0.0005,
            "status": "success"
        }
    
    # Matches the method path in your PromptCRUD
    monkeypatch.setattr(
        "app.connector.eden_client.EdenAIClient.call_factory_model", 
        mock_call
    )

@pytest.fixture(autouse=True)
def mock_factory(monkeypatch):
    """Mocks the AIModelFactory to avoid DB lookups for model configurations."""
    class MockModel:
        def __init__(self, model_id):
            self.model = model_id

    async def mock_create(self, model_id):
        return MockModel(model_id)

    monkeypatch.setattr(
        "app.factory.domain.factory.ai_model_factory.AIModelFactory.create", 
        mock_create
    )

# --- EXISTING FIXTURES ---

@pytest.fixture
def test_user_token(login_tokens):
    """Fixture to get an authenticated token for testing."""
    token = login_tokens.get("superadmin")
    if not token:
        pytest.skip("Could not authenticate test user")
    return token

@pytest.fixture
def comparison_id(test_user_token):
    """Fixture to create a comparison and return its ID."""
    headers = {"Authorization": f"Bearer {test_user_token}"}
    
    form_data = {"user_prompt": "What is the capital of France?"}
    params = {
        "model_id_1": "gpt-4o-mini",
        "model_id_2": "gemini-2.0-flash",
        "page": "pytest_test_page"
    }
    
    response = client.post(
        "/prompts/compare",
        params=params,
        data=form_data,
        headers=headers
    )
    
    assert response.status_code == 201, f"Failed to create comparison: {response.text}"
    comparison = response.json()
    return comparison.get("comparison_id")

# --- TEST CASES ---

def test_create_comparison(test_user_token):
    """Test creating a model comparison."""
    headers = {"Authorization": f"Bearer {test_user_token}"}
    
    form_data = {"user_prompt": "What is 2+2?"}
    params = {
        "model_id_1": "gpt-4o-mini",
        "model_id_2": "gemini-2.0-flash",
        "page": "test_create_comparison"
    }
    
    response = client.post(
        "/prompts/compare",
        params=params,
        data=form_data,
        headers=headers
    )
    
    assert response.status_code == 201
    comparison = response.json()
    assert "comparison_id" in comparison
    assert "responses" in comparison
    assert len(comparison["responses"]) == 2
    # Verify mock data is being used
    assert "Mock response" in comparison["responses"][0]["generated_response"]


def test_get_comparison(test_user_token, comparison_id):
    """Test retrieving a specific comparison."""
    headers = {"Authorization": f"Bearer {test_user_token}"}
    
    response = client.get(
        f"/prompts/comparisons/{comparison_id}",
        headers=headers
    )
    
    assert response.status_code == 200
    comparison = response.json()
    assert comparison["comparison_id"] == comparison_id


def test_get_comparison_not_found(test_user_token):
    """Test retrieving a non-existent comparison."""
    headers = {"Authorization": f"Bearer {test_user_token}"}
    
    # Using a valid-format but non-existent ID
    response = client.get(
        "/prompts/comparisons/00000000-0000-0000-0000-000000000000",
        headers=headers
    )
    
    assert response.status_code == 404


def test_list_comparisons_user(test_user_token, comparison_id):
    """Test listing all comparisons for a user."""
    headers = {"Authorization": f"Bearer {test_user_token}"}
    
    response = client.get(
        "/prompts/list_comparisons_user",
        headers=headers
    )
    
    assert response.status_code == 200
    comparisons = response.json()
    assert isinstance(comparisons, list)
    assert any(c["comparison_id"] == comparison_id for c in comparisons)


def test_list_comparisons_page(test_user_token, comparison_id):
    """Test listing comparisons for a specific page."""
    headers = {"Authorization": f"Bearer {test_user_token}"}
    
    response = client.get(
        "/prompts/list_comparisons_page",
        params={"page": "pytest_test_page"},
        headers=headers
    )
    
    assert response.status_code == 200
    comparisons = response.json()
    assert any(c["comparison_id"] == comparison_id for c in comparisons)


def test_comparison_has_required_fields(test_user_token, comparison_id):
    """Test that a comparison contains all required fields."""
    headers = {"Authorization": f"Bearer {test_user_token}"}
    
    response = client.get(
        f"/prompts/comparisons/{comparison_id}",
        headers=headers
    )
    
    assert response.status_code == 200
    comparison = response.json()
    
    required_fields = [
        "comparison_id", "user_prompt", "responses", 
        "page", "tokens_in", "total_cost", "created_at"
    ]
    for field in required_fields:
        assert field in comparison