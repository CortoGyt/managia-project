import pytest
from io import BytesIO
from datetime import datetime

@pytest.mark.videos
class TestVideoFlow:
    """Tests for video upload, sorting, and async processing mocks."""

    @pytest.fixture(autouse=True)
    def mock_video_services(self, monkeypatch):
        """Mocks both the initial request and the async polling."""
        async def mock_call(*args, **kwargs):
            return {"public_id": "mock_vid_123", "cost": 0.0}

        async def mock_wait(*args, **kwargs):
            return "https://example.com/demo.mp4", 0.10

        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.call_factory_model", 
            mock_call
        )
        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.wait_for_video", 
            mock_wait
        )

    def test_upload_video(self, client, login_tokens, doc_tracker):
        """Test uploading a video file and tracking the DB record."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        
        video_file = BytesIO(b"fake-video-mp4-content")
        files = {"file": ("demo.mp4", video_file, "video/mp4")}
        
        response = client.post("/video/upload", files=files, headers=headers)
        
        assert response.status_code in [200, 201]
        data = response.json()
        
        video_id = data.get("id") or data.get("_id")
        assert video_id is not None
        doc_tracker.track("videos", video_id)

    def test_get_videos_filtered_and_sorted(self, client, login_tokens, test_formateur_user):
        """Verify email filtering and created_at sorting logic."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        user_email = test_formateur_user["email"].lower()
        
        # Test with query parameters
        response = client.get(f"/video?user_email={user_email}&sort=desc", headers=headers)
        
        assert response.status_code == 200
        videos = response.json()
        assert isinstance(videos, list)
        
        if len(videos) > 1:
            for i in range(len(videos) - 1):
                # Check user filter
                assert videos[i].get("user_email") == user_email
                # Check sort order (Newest -> Oldest)
                v1 = videos[i].get("created_at")
                v2 = videos[i+1].get("created_at")
                if v1 and v2:
                    assert v1 >= v2

    def test_delete_video(self, client, login_tokens, mongo_access):
        """Manually insert a video doc and test its deletion."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        
        # Use mongo_access directly to create a target for deletion
        # Note: Ensure mongo_access.videos_collection exists in your connector
        test_doc = {
            "filename": "cleanup_test.mp4",
            "user_email": "test@test.com",
            "created_at": datetime.utcnow().isoformat()
        }
        
        # Using the direct collection name to avoid truthiness errors
        result = mongo_access.db["videos"].insert_one(test_doc)
        video_id = str(result.inserted_id)

        response = client.delete(f"/video/{video_id}", headers=headers)
        assert response.status_code in [200, 204]

    def test_video_unauthorized(self, client):
        """Ensure endpoints are protected against unauthenticated users."""
        response = client.get("/video")
        assert response.status_code in [401, 403]