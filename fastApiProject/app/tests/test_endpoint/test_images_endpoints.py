import pytest
from io import BytesIO

@pytest.mark.images
class TestImageFlow:
    """Tests for image generation, retrieval, and cleanup."""

    @pytest.fixture(autouse=True)
    def mock_image_service(self, monkeypatch):
        """Mocks call_factory_model to return a parsed image response."""
        async def mock_call(*args, **kwargs):
            return {
                "image_url": "https://example.com/mock_image.png",
                "cost": 0.02
            }

        # We patch the factory method because EdenAIClient uses it for all AI calls
        monkeypatch.setattr(
            "app.connector.eden_client.EdenAIClient.call_factory_model",
            mock_call
        )

    def test_upload_image_as_student(self, client, login_tokens, mongo_access, doc_tracker):
        """Test generating/uploading an image via the endpoint."""
        from datetime import datetime, timedelta
        from bson import ObjectId

        headers = {"Authorization": f"Bearer {login_tokens['student']}"}

        # Setup: Get student user ID and org from DB to create session
        student_user = mongo_access.users_collection.find_one({"email": "test.forme@test.com"})
        assert student_user is not None, "Test user test.forme@test.com not found"
        student_id = student_user["_id"]
        student_org_id = student_user["organism_id"]

        # Create test group with student as member
        group = mongo_access.group_collection.insert_one({
            "name": "Test Group Images",
            "organism_id": student_org_id,
            "membres": [str(student_id)],
            "created_at": datetime.utcnow()
        })
        doc_tracker.track("group", group.inserted_id)

        # Create session with dall-e-3 in model_allocation
        now = datetime.utcnow()
        session = mongo_access.sessions_collection.insert_one({
            "name": "Test Session Images",
            "start_time": now - timedelta(hours=1),
            "end_time": now + timedelta(hours=1),
            "group_id": group.inserted_id,
            "organization_id": student_org_id,
            "model_allocation": ["dall-e-3"],
            "status": "À venir",
            "is_active": True,
            "created_at": datetime.utcnow()
        })
        doc_tracker.track("sessions", session.inserted_id)

        # Use the actual image generation endpoint with a valid JSON payload
        payload = {
            "prompt": "A futuristic city skyline at sunset",
            "model_id": "dall-e-3"
        }
        response = client.post("/images/generate-image/", json=payload, headers=headers)

        assert response.status_code in [200, 201]
        data = response.json()

        # Extract ID for cleanup tracking
        image_id = data.get("id") or data.get("_id")
        assert image_id is not None
        doc_tracker.track("image", image_id)

    def test_get_user_images_integrity(self, client, login_tokens):
        """Verify the user can retrieve their generated images list."""
        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}

        response = client.get("/images/user-images/", headers=headers)

        assert response.status_code == 200
        images = response.json()
        assert isinstance(images, list)

        if len(images) > 0:
            sample = images[0]
            # Ensure at least one form of path/URL is present
            assert any(k in sample for k in ["url", "image_url", "path"])

    def test_delete_image_permissions(self, client, login_tokens):
        """Test image deletion logic."""
        headers = {"Authorization": f"Bearer {login_tokens['student']}"}

        # Use a syntactically valid MongoDB ObjectId string
        fake_id = "507f1f77bcf86cd799439011"

        response = client.delete(f"/images/delete-image/{fake_id}", headers=headers)

        # 404 is acceptable if the record doesn't exist; 401/403 would mean auth failure
        assert response.status_code in [200, 204, 404]

    def test_get_images_unauthorized(self, client):
        """Verify that guests cannot access the image gallery."""
        response = client.get("/images/user-images/")
        assert response.status_code == 401
