import pytest
from fastapi.testclient import TestClient
from main import app
from app.connector.connectorBDD import MongoAccess

client = TestClient(app)
db = MongoAccess()


@pytest.fixture
def test_user_token(login_tokens):
    """Fixture to get an authenticated token for testing."""
    # Use the superadmin token from login_tokens fixture
    token = login_tokens.get("superadmin")
    if not token:
        pytest.skip("Could not authenticate test user")
    return token


@pytest.fixture
def comparison_id(test_user_token):
    """Fixture to create a comparison and return its ID."""
    headers = {"Authorization": f"Bearer {test_user_token}"}
    
    files = {"user_prompt": (None, "What is the capital of France?")}
    params = {
        "model_id_1": "gpt-4o-mini",
        "model_id_2": "gemini-2.0-flash",
        "page": "pytest_test_page"
    }
    
    response = client.post(
        "/prompts/compare",
        params=params,
        data=files,
        headers=headers
    )
    
    assert response.status_code == 201, f"Failed to create comparison: {response.text}"
    comparison = response.json()
    return comparison.get("comparison_id")


def test_create_comparison(test_user_token):
    """Test creating a model comparison."""
    headers = {"Authorization": f"Bearer {test_user_token}"}
    
    files = {"user_prompt": (None, "What is 2+2?")}
    params = {
        "model_id_1": "gpt-4o-mini",
        "model_id_2": "gemini-2.0-flash",
        "page": "test_create_comparison"
    }
    
    response = client.post(
        "/prompts/compare",
        params=params,
        data=files,
        headers=headers
    )
    
    assert response.status_code == 201
    comparison = response.json()
    assert "comparison_id" in comparison
    assert "responses" in comparison
    assert len(comparison["responses"]) == 2
    assert comparison["responses"][0]["model_id"] == "gpt-4o-mini"
    assert comparison["responses"][1]["model_id"] == "gemini-2.0-flash"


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
    assert "responses" in comparison
    assert len(comparison["responses"]) == 2


def test_get_comparison_not_found(test_user_token):
    """Test retrieving a non-existent comparison."""
    headers = {"Authorization": f"Bearer {test_user_token}"}
    
    response = client.get(
        "/prompts/comparisons/nonexistent-id",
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
    # Should contain at least the comparison we created in the fixture
    assert len(comparisons) > 0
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
    assert isinstance(comparisons, list)
    # Should contain the comparison we created for this page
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
    
    # Check main fields
    assert "comparison_id" in comparison
    assert "user_prompt" in comparison
    assert "responses" in comparison
    assert "page" in comparison
    assert "tokens_in" in comparison
    assert "total_cost" in comparison
    assert "created_at" in comparison
    
    # Check response fields
    for response_item in comparison["responses"]:
        assert "model_id" in response_item
        assert "generated_response" in response_item
        assert "cost" in response_item
        assert "tokens_out" in response_item
