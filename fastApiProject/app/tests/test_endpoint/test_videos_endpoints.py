import pytest
from io import BytesIO
from datetime import datetime

@pytest.mark.videos
class TestVideoFlow:
    """Tests for video upload, timestamp sorting, and user filtering."""

    def test_upload_video(self, client, login_tokens, doc_tracker):
        """Test uploading a 'fake' video file."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        
        # Simulate video binary data
        video_file = BytesIO(b"fake-video-mp4-content")
        files = {"file": ("demo.mp4", video_file, "video/mp4")}
        
        response = client.post("/video/upload", files=files, headers=headers)
        
        assert response.status_code in [200, 201]
        data = response.json()
        
        video_id = data.get("id") or data.get("_id")
        doc_tracker.track("videos", video_id)
        assert "url" in data or "path" in data

    def test_get_videos_filtered_and_sorted(self, client, login_tokens, test_formateur_user):
        """Verify that filtering by email and sorting by date actually works."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        user_email = test_formateur_user["email"].lower()
        
        # Fetch videos with query parameters
        response = client.get(f"/video?user_email={user_email}&sort=desc", headers=headers)
        
        assert response.status_code == 200
        videos = response.json()
        assert isinstance(videos, list)
        
        if len(videos) > 1:
            for i in range(len(videos) - 1):
                # 1. Verify User Filter
                assert videos[i].get("user_email") == user_email
                
                # 2. Verify Date Sort (Newest first)
                v1 = videos[i].get("created_at")
                v2 = videos[i+1].get("created_at")
                if v1 and v2:
                    assert v1 >= v2, f"Sorting failed: {v1} is not newer than {v2}"

    def test_delete_video(self, client, login_tokens, mongo_access):
        """Test deleting a video record."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        
        # Manually insert a record to ensure we have something to delete
        result = mongo_access.db["videos"].insert_one({
            "filename": "delete_me.mp4",
            "user_email": "test@test.com",
            "created_at": datetime.utcnow().isoformat()
        })
        video_id = str(result.inserted_id)

        response = client.delete(f"/video/{video_id}", headers=headers)
        assert response.status_code in [200, 204]

    def test_video_unauthorized(self, client):
        """Ensure public access is denied."""
        response = client.get("/video")
        assert response.status_code in [401, 403]