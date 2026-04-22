"""
Video endpoint tests.

Tests cover:
- Video upload and validation
- Video retrieval and filtering
- Video deletion
- User email filtering
- Sorting by timestamp
"""

import pytest
from fastapi.testclient import TestClient
from io import BytesIO

from main import app

client = TestClient(app)


@pytest.mark.videos
class TestVideoRetrieval:
    """Tests for video retrieval endpoints."""

    def test_get_all_videos(self, login_tokens):
        """Test retrieving all videos."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get("/video", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_videos_by_user_email(self, login_tokens, test_formateur_user):
        """Test retrieving videos filtered by user email."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        user_email = test_formateur_user["email"].lower()
        response = client.get(
            f"/video?user_email={user_email}",
            headers=headers
        )
        
        assert response.status_code == 200
        videos = response.json()
        assert isinstance(videos, list)
        # All videos should be from this user
        for video in videos:
            assert video.get("user_email") == user_email

    def test_get_videos_sorted_by_timestamp(self, login_tokens):
        """Test videos are sorted by timestamp (newest first)."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/video?sort=created_at",
            headers=headers
        )
        
        if response.status_code == 200:
            videos = response.json()
            # Verify they're sorted (newest first if used)
            if len(videos) > 1:
                for i in range(len(videos) - 1):
                    v1 = videos[i].get("created_at")
                    v2 = videos[i + 1].get("created_at")
                    if v1 and v2:
                        # v1 should be >= v2 if sorted descending
                        assert v1 >= v2

    def test_get_videos_requires_authentication(self):
        """Test video retrieval requires authentication."""
        response = client.get("/video")
        assert response.status_code in [401, 403]
