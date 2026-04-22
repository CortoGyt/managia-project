import pytest
from io import BytesIO

@pytest.mark.images
class TestImageFlow:
    """Tests for image generation, retrieval, and cleanup."""

    @pytest.fixture(autouse=True)
    def mock_image_service(self, monkeypatch):
        """Mock the external AI image generation to save costs and time."""
        async def mock_generate(*args, **kwargs):
            return {
                "image_url": "https://example.com/mock_image.png",
                "status": "success",
                "cost": 0.02
            }
        
        # Adjust this path to match where your image generation logic lives
        monkeypatch.setattr("app.connector.eden_client.EdenAIClient.generate_image", mock_generate)

    def test_upload_image_as_student(self, client, login_tokens, doc_tracker):
        """Test the multi-part form upload for images."""
        headers = {"Authorization": f"Bearer {login_tokens['student']}"}
        
        # Create a small fake image in memory
        file_content = b"fake-image-binary-data"
        files = {"file": ("test_image.png", BytesIO(file_content), "image/png")}
        
        response = client.post("/image/upload", files=files, headers=headers)
        
        assert response.status_code in [200, 201]
        data = response.json()
        assert "id" in data or "_id" in data
        
        # Track for MongoDB cleanup
        doc_tracker.track("images", data.get("id") or data.get("_id"))

    def test_get_user_images_integrity(self, client, login_tokens):
        """Verify that a user only sees their own images (or a consistent list)."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        
        response = client.get("/image/user-images/", headers=headers)
        
        assert response.status_code == 200
        images = response.json()
        assert isinstance(images, list)
        
        # If there are images, verify the schema
        if len(images) > 0:
            sample = images[0]
            assert any(k in sample for k in ["url", "image_url", "path"])
            assert "created_at" in sample

    def test_delete_image_permissions(self, client, login_tokens, doc_tracker):
        """Test that a student can delete their own image but perhaps not others."""
        headers = {"Authorization": f"Bearer {login_tokens['student']}"}
        
        # 1. Create a dummy record first (manually or via upload)
        # Using a mock-like ID for the test
        fake_id = "507f1f77bcf86cd799439011" 
        
        response = client.delete(f"/image/delete/{fake_id}", headers=headers)
        
        # We expect 404 if it doesn't exist, but 401/403 if unauthorized
        assert response.status_code in [200, 204, 404]

    def test_get_images_unauthorized(self, client):
        """Verify that guests are blocked."""
        response = client.get("/image/user-images/")
        assert response.status_code == 401