from datetime import datetime, timezone

import pytest


@pytest.mark.videos
class TestVideoFlow:
    """Tests for video upload, sorting, and async processing mocks."""

    @pytest.fixture(autouse=True)
    def mock_video_services(self, monkeypatch):
        """Mocks both the initial request, the async polling, and the model factory."""
        async def mock_call(*args, **kwargs):
            return {"public_id": "mock_vid_123", "cost": 0.0}

        async def mock_wait(*args, **kwargs):
            return "https://example.com/demo.mp4", 0.10

        class DummyModel:
            model = "dummy"
            provider = "dummy"

        async def mock_factory_create(self, model_id):
            return DummyModel()

        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.call_factory_model",
            mock_call
        )
        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.wait_for_video",
            mock_wait
        )
        monkeypatch.setattr(
            "app.factory.domain.factory.ai_model_factory.AIModelFactory.create",
            mock_factory_create
        )

    def test_upload_video(self, client, login_tokens, mongo_access, doc_tracker):
        """Test uploading a video and tracking the DB record."""
        from datetime import timedelta

        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}

        # Setup: Get formateur user ID and org from DB to create session
        formateur_user = mongo_access.users_collection.find_one({"email": "test.formateur@test.com"})
        assert formateur_user is not None, "Test user test.formateur@test.com not found"
        formateur_id = formateur_user["_id"]
        formateur_org_id = formateur_user["organism_id"]

        # Create test group with formateur as member
        group = mongo_access.group_collection.insert_one({
            "name": "Test Group Videos",
            "organism_id": formateur_org_id,
            "membres": [str(formateur_id)],
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("group", group.inserted_id)

        # Create session with amazon-nova-reel-1-0 in model_allocation
        now = datetime.now(timezone.utc)
        session = mongo_access.sessions_collection.insert_one({
            "name": "Test Session Videos",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group.inserted_id,
            "organization_id": formateur_org_id,
            "model_allocation": ["amazon-nova-reel-1-0"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.now(timezone.utc)
        })
        doc_tracker.track("sessions", session.inserted_id)

        payload = {
            "prompt": "A test video prompt",
            "model_id": "amazon-nova-reel-1-0"  # Use a model_id that exists in config
        }
        response = client.post("/videos/generate-video/", json=payload, headers=headers)

        assert response.status_code in [200, 201]
        data = response.json()
        video_id = data.get("id") or data.get("_id")
        assert video_id is not None
        doc_tracker.track("video", video_id)

    def test_get_videos_filtered_and_sorted(self, client, login_tokens, formateur_credentials):
        """Verify email filtering and created_at sorting logic."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}
        user_email = formateur_credentials["email"].lower()

        # Test with query parameters
        response = client.get(f"/videos?user_email={user_email}&sort=desc", headers=headers)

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

    def test_delete_video(self, client, login_tokens, mongo_access, formateur_credentials, doc_tracker):
        """Manually insert a video doc and test its deletion."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}

        # Insert into the correct collection and use the test user's email
        test_doc = {
            "filename": "cleanup_test.mp4",
            "user_email": formateur_credentials["email"].lower(),
            "prompt": "Test delete video",
            "video_url": "PENDING",
            "public_id": "mock_vid_123",
            "cost": 0.0,
            "tokens_in": 5,
            "modelused": "video-model-1",
            "type": "video",
            "created_at": datetime.now(timezone.utc)
        }

        result = mongo_access.video_collection.insert_one(test_doc)
        video_id = str(result.inserted_id)
        doc_tracker.track("video", result.inserted_id)

        response = client.delete(f"/videos/delete-video/{video_id}", headers=headers)
        assert response.status_code in [200, 204]

    def test_video_unauthorized(self, client):
        """Ensure endpoints are protected against unauthenticated users."""
        response = client.get("/videos")
        assert response.status_code in [401, 403]
