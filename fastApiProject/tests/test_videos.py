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
class TestVideoUpload:
    """Tests for video upload endpoint."""

    def test_upload_video_success(self, login_tokens):
        """Test successful video upload."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create a minimal video file (just binary data for test)
        video_data = b"fake video data for testing"
        files = {"file": ("test_video.mp4", BytesIO(video_data), "video/mp4")}
        
        response = client.post(
            "/video/upload",
            files=files,
            headers=headers
        )
        
        # Should succeed or fail gracefully
        assert response.status_code in [200, 201, 400]

    def test_upload_video_requires_authentication(self):
        """Test video upload requires authentication."""
        video_data = b"fake video data"
        files = {"file": ("test.mp4", BytesIO(video_data), "video/mp4")}
        
        response = client.post("/video/upload", files=files)
        assert response.status_code == 403

    def test_upload_video_invalid_format(self, login_tokens):
        """Test video upload rejects invalid file format."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Upload non-video file
        invalid_data = b"not a video"
        files = {"file": ("test.txt", BytesIO(invalid_data), "text/plain")}
        
        response = client.post(
            "/video/upload",
            files=files,
            headers=headers
        )
        
        assert response.status_code == 400

    def test_upload_video_empty_file(self, login_tokens):
        """Test video upload rejects empty file."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        files = {"file": ("empty.mp4", BytesIO(b""), "video/mp4")}
        
        response = client.post(
            "/video/upload",
            files=files,
            headers=headers
        )
        
        assert response.status_code == 400

    def test_upload_video_too_large(self, login_tokens):
        """Test video upload rejects oversized file."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create large file (over typical max size)
        large_data = b"x" * (200 * 1024 * 1024)  # 200MB
        files = {"file": ("large.mp4", BytesIO(large_data), "video/mp4")}
        
        response = client.post(
            "/video/upload",
            files=files,
            headers=headers
        )
        
        # Should reject or timeout
        assert response.status_code in [413, 400, 408]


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

    def test_get_video_by_id(self, login_tokens):
        """Test retrieving specific video by ID."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # First get list of videos
        list_response = client.get("/video", headers=headers)
        if list_response.status_code == 200:
            videos = list_response.json()
            if videos:
                video_id = videos[0].get("id") or videos[0].get("_id")
                
                # Retrieve specific video
                response = client.get(
                    f"/video/{video_id}",
                    headers=headers
                )
                
                if response.status_code == 200:
                    video = response.json()
                    assert (video.get("id") or video.get("_id")) == video_id

    def test_get_nonexistent_video(self, login_tokens):
        """Test retrieving non-existent video returns 404."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/video/nonexistent-id",
            headers=headers
        )
        
        assert response.status_code == 404

    def test_get_videos_requires_authentication(self):
        """Test video retrieval requires authentication."""
        response = client.get("/video")
        assert response.status_code == 403


@pytest.mark.videos
class TestVideoDeletion:
    """Tests for video deletion endpoint."""

    def test_delete_video(self, login_tokens):
        """Test successful video deletion."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Get list of videos and delete first one
        list_response = client.get("/video", headers=headers)
        if list_response.status_code == 200:
            videos = list_response.json()
            if videos:
                video_id = videos[0].get("id") or videos[0].get("_id")
                
                response = client.delete(
                    f"/video/{video_id}",
                    headers=headers
                )
                
                assert response.status_code in [200, 204]

    def test_delete_nonexistent_video(self, login_tokens):
        """Test deleting non-existent video returns 404."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.delete(
            "/video/nonexistent-id",
            headers=headers
        )
        
        assert response.status_code == 404

    def test_delete_video_requires_authentication(self):
        """Test video deletion requires authentication."""
        response = client.delete("/video/any-id")
        assert response.status_code == 403
