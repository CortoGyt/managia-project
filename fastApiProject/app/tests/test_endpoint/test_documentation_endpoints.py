import pytest

@pytest.mark.documentation
class TestDocumentationRetrieval:
    """Tests for documentation retrieval with fallback for empty databases."""

    @pytest.fixture(autouse=True)
    def ensure_test_doc(self, mongo_access, doc_tracker):
        """Ensures at least one documentation entry exists for the tests."""
        doc_data = {
            "titre": "Test Doc",
            "categorie": "general",
            "contenu": "Lorum Ipsum",
            "is_active": True
        }
        # Using update_one with upsert to prevent duplicates but ensure existence
        result = mongo_access.documentation_collection.update_one(
            {"titre": "Test Doc"}, 
            {"$set": doc_data}, 
            upsert=True
        )
        
        # Track for cleanup if it's a new insertion
        if result.upserted_id:
            doc_tracker.suivre("documentation", result.upserted_id)

    def test_get_all_documentation(self, client, login_tokens):
        """Test retrieving all documentation."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        
        response = client.get("/documentation/all_docs/", headers=headers)
        
        assert response.status_code == 200
        docs = response.json()
        assert isinstance(docs, list)
        assert len(docs) >= 1  # Should be at least our 'Test Doc'
        assert any("titre" in d and d["titre"] == "Test Doc" for d in docs)

    def test_get_documentation_by_category(self, client, login_tokens):
        """Test retrieving documentation by category."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        
        # Test existing category
        response = client.get("/documentation/docs/?categorie=general", headers=headers)
        assert response.status_code == 200
        docs = response.json()
        assert isinstance(docs, list)
        assert all(d.get("categorie") == "general" for d in docs)

    def test_get_documentation_non_existent_category(self, client, login_tokens):
        """Test retrieving documentation with non-existent category returns empty list."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        
        response = client.get("/documentation/docs/?categorie=void-category", headers=headers)
        
        assert response.status_code == 200
        assert response.json() == []

    def test_documentation_requires_authentication(self, client):
        """Verify 401 Unauthorized for guests."""
        response = client.get("/documentation/all_docs/")
        assert response.status_code == 401

@pytest.mark.documentation
class TestDocumentationMetadata:
    """Tests for specific document metadata structure."""

    def test_documentation_has_required_fields(self, client, login_tokens):
        """Check the schema of the returned documentation objects."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        
        response = client.get("/documentation/all_docs/", headers=headers)
        docs = response.json()
        
        # Test the structure of our 'Test Doc'
        target_doc = next((d for d in docs if d.get("titre") == "Test Doc"), None)
        assert target_doc is not None
        assert "categorie" in target_doc
        assert "is_active" in target_doc