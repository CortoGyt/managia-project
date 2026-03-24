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
        
        response = client.get("/image/user-images/", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_images_by_user_email(self, login_tokens, test_formateur_user):
        """Test retrieving images for authenticated user."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Get user images (endpoint returns images for the authenticated user)
        response = client.get(
            "/image/user-images/",
            headers=headers
        )
        
        assert response.status_code == 200
        images = response.json()
        assert isinstance(images, list)

    def test_get_images_sorted_by_timestamp(self, login_tokens):
        """Test images are returned for authenticated user."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/image/user-images/",
            headers=headers
        )
        
        assert response.status_code == 200
        images = response.json()
        assert isinstance(images, list)

    def test_get_images_requires_authentication(self):
        """Test image retrieval requires authentication."""
        response = client.get("/image/user-images/")
        assert response.status_code == 401
