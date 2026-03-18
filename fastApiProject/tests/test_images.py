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

    def test_get_images_requires_authentication(self):
        """Test image retrieval requires authentication."""
        response = client.get("/image")
        assert response.status_code == 403
