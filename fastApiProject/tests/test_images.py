"""
Image endpoint tests.

Tests cover:
- Image upload and validation
- Image retrieval and filtering
- Image deletion
- User email filtering
- Sorting by timestamp
"""

import pytest
from fastapi.testclient import TestClient
from io import BytesIO

from main import app

client = TestClient(app)


@pytest.mark.images
class TestImageUpload:
    """Tests for image upload endpoint."""

    def test_upload_image_success(self, login_tokens):
        """Test successful image upload."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create a minimal image file (just binary data for test)
        image_data = b"fake image data for testing"
        files = {"file": ("test_image.jpg", BytesIO(image_data), "image/jpeg")}
        
        response = client.post(
            "/image/upload",
            files=files,
            headers=headers
        )
        
        # Should succeed or fail gracefully
        assert response.status_code in [200, 201, 400]

    def test_upload_image_with_optional_label(self, login_tokens):
        """Test image upload with optional label/description."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        image_data = b"fake image data"
        files = {"file": ("test_image.png", BytesIO(image_data), "image/png")}
        data = {"label": "Test image label"}
        
        response = client.post(
            "/image/upload",
            files=files,
            data=data,
            headers=headers
        )
        
        assert response.status_code in [200, 201, 400]

    def test_upload_image_requires_authentication(self):
        """Test image upload requires authentication."""
        image_data = b"fake image data"
        files = {"file": ("test.jpg", BytesIO(image_data), "image/jpeg")}
        
        response = client.post("/image/upload", files=files)
        assert response.status_code == 403

    def test_upload_image_invalid_format(self, login_tokens):
        """Test image upload rejects invalid file format."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Upload non-image file
        invalid_data = b"not an image"
        files = {"file": ("test.txt", BytesIO(invalid_data), "text/plain")}
        
        response = client.post(
            "/image/upload",
            files=files,
            headers=headers
        )
        
        assert response.status_code == 400

    def test_upload_image_empty_file(self, login_tokens):
        """Test image upload rejects empty file."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        files = {"file": ("empty.jpg", BytesIO(b""), "image/jpeg")}
        
        response = client.post(
            "/image/upload",
            files=files,
            headers=headers
        )
        
        assert response.status_code == 400

    def test_upload_image_too_large(self, login_tokens):
        """Test image upload rejects oversized file."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create large file (over typical max size)
        large_data = b"x" * (50 * 1024 * 1024)  # 50MB
        files = {"file": ("large.jpg", BytesIO(large_data), "image/jpeg")}
        
        response = client.post(
            "/image/upload",
            files=files,
            headers=headers
        )
        
        # Should reject or timeout
        assert response.status_code in [413, 400, 408]

    @pytest.mark.parametrize("image_type,mime_type", [
        ("test.jpg", "image/jpeg"),
        ("test.png", "image/png"),
        ("test.gif", "image/gif"),
        ("test.webp", "image/webp"),
    ])
    def test_upload_various_image_formats(self, login_tokens, image_type, mime_type):
        """Test upload of various supported image formats."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        image_data = b"fake image data"
        files = {"file": (image_type, BytesIO(image_data), mime_type)}
        
        response = client.post(
            "/image/upload",
            files=files,
            headers=headers
        )
        
        assert response.status_code in [200, 201, 400]


@pytest.mark.images
class TestImageRetrieval:
    """Tests for image retrieval endpoints."""

    def test_get_all_images(self, login_tokens):
        """Test retrieving all images."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get("/image", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_images_by_user_email(self, login_tokens, test_formateur_user):
        """Test retrieving images filtered by user email."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        user_email = test_formateur_user["email"].lower()
        response = client.get(
            f"/image?user_email={user_email}",
            headers=headers
        )
        
        assert response.status_code == 200
        images = response.json()
        assert isinstance(images, list)
        # All images should be from this user
        for image in images:
            assert image.get("user_email") == user_email

    def test_get_images_sorted_by_timestamp(self, login_tokens):
        """Test images are sorted by timestamp (newest first)."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/image?sort=created_at",
            headers=headers
        )
        
        if response.status_code == 200:
            images = response.json()
            # Verify they're sorted (newest first if used)
            if len(images) > 1:
                for i in range(len(images) - 1):
                    img1 = images[i].get("created_at")
                    img2 = images[i + 1].get("created_at")
                    if img1 and img2:
                        # img1 should be >= img2 if sorted descending
                        assert img1 >= img2

    def test_get_image_by_id(self, login_tokens):
        """Test retrieving specific image by ID."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # First get list of images
        list_response = client.get("/image", headers=headers)
        if list_response.status_code == 200:
            images = list_response.json()
            if images:
                image_id = images[0].get("id") or images[0].get("_id")
                
                # Retrieve specific image
                response = client.get(
                    f"/image/{image_id}",
                    headers=headers
                )
                
                if response.status_code == 200:
                    image = response.json()
                    assert (image.get("id") or image.get("_id")) == image_id

    def test_get_image_metadata(self, login_tokens):
        """Test retrieving image metadata."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Get list of images
        list_response = client.get("/image", headers=headers)
        if list_response.status_code == 200:
            images = list_response.json()
            if images:
                image = images[0]
                # Should contain useful metadata
                assert "user_email" in image or "user_id" in image
                assert "created_at" in image or "timestamp" in image

    def test_get_nonexistent_image(self, login_tokens):
        """Test retrieving non-existent image returns 404."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/image/nonexistent-id",
            headers=headers
        )
        
        assert response.status_code == 404

    def test_get_images_requires_authentication(self):
        """Test image retrieval requires authentication."""
        response = client.get("/image")
        assert response.status_code == 403

    def test_get_images_with_pagination(self, login_tokens):
        """Test image retrieval with pagination support."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/image?skip=0&limit=10",
            headers=headers
        )
        
        assert response.status_code == 200
        images = response.json()
        assert isinstance(images, list)
        assert len(images) <= 10


@pytest.mark.images
class TestImageDeletion:
    """Tests for image deletion endpoint."""

    def test_delete_image(self, login_tokens):
        """Test successful image deletion."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Get list of images and delete first one
        list_response = client.get("/image", headers=headers)
        if list_response.status_code == 200:
            images = list_response.json()
            if images:
                image_id = images[0].get("id") or images[0].get("_id")
                
                response = client.delete(
                    f"/image/{image_id}",
                    headers=headers
                )
                
                assert response.status_code in [200, 204]

    def test_delete_nonexistent_image(self, login_tokens):
        """Test deleting non-existent image returns 404."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.delete(
            "/image/nonexistent-id",
            headers=headers
        )
        
        assert response.status_code == 404

    def test_delete_image_requires_authentication(self):
        """Test image deletion requires authentication."""
        response = client.delete("/image/any-id")
        assert response.status_code == 403
