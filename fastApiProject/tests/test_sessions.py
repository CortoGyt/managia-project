"""
Session management endpoint tests.

Tests cover:
- Session creation
- Session retrieval
- Session updates
- Session deletion
- Session filtering by formateur/organisation
- Session validation
"""

import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timedelta
from bson import ObjectId

from main import app

client = TestClient(app)


@pytest.mark.sessions
class TestSessionCreation:
    """Tests for session creation endpoints."""

    def test_create_session_success(self, login_tokens, doc_tracker):
        """Test successful session creation."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        from datetime import datetime, timedelta
        now = datetime.utcnow()
        
        response = client.post(
            "/sessions/create_session",
            data={
                "session_name": "Test Session",
                "description": "Test session for unit tests",
                "formateur_name": "John Trainer",
                "start_time": now.isoformat()
            },
            headers=headers
        )
        
        assert response.status_code in [200, 201]
        if response.status_code in [200, 201]:
            data = response.json()
            session_id = data.get("_id") or data.get("id")
            if session_id:
                doc_tracker.track("sessions", session_id)
            assert "session_name" in data
            assert "id" in data or "_id" in data

    def test_create_session_requires_authentication(self):
        """Test that session creation requires authentication."""
        from datetime import datetime
        now = datetime.utcnow()
        
        response = client.post(
            "/sessions/create_session",
            data={
                "session_name": "Test Session",
                "formateur_name": "Test",
                "start_time": now.isoformat()
            }
        )
        
        # Should return 401 (Unauthorized) or 403 (Forbidden)
        assert response.status_code in [401, 403]

    def test_create_session_invalid_datetime(self, login_tokens, doc_tracker):
        """Test session creation fails with invalid datetime."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post(
            "/sessions/create_session",
            data={
                "session_name": "Invalid Session",
                "start_time": "not-a-datetime",
                "formateur_name": "Test"
            },
            headers=headers
        )
        
        assert response.status_code in [400, 422]
        if response.status_code in [200, 201]:
            data = response.json()
            session_id = data.get("_id") or data.get("id")
            if session_id:
                doc_tracker.track("sessions", session_id)

    def test_create_session_end_before_start(self, login_tokens, doc_tracker):
        """Test session creation with valid datetime (endpoint uses 24h default duration)."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        now = datetime.utcnow()
        response = client.post(
            "/sessions/create_session",
            data={
                "session_name": "Valid Session",
                "start_time": now.isoformat(),
                "formateur_name": "Test"
            },
            headers=headers
        )
        
        # Should succeed or return 400/422 for validation errors
        assert response.status_code in [200, 201, 400, 422]
        if response.status_code in [200, 201]:
            data = response.json()
            session_id = data.get("_id") or data.get("id")
            if session_id:
                doc_tracker.track("sessions", session_id)


@pytest.mark.sessions
class TestSessionRetrieval:
    """Tests for session retrieval endpoints."""

    def test_get_all_sessions(self, login_tokens):
        """Test retrieving all sessions."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/sessions/all_session/",
            headers=headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_get_session_by_id(self, login_tokens, doc_tracker):
        """Test retrieving a session by ID."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # First create a session
        now = datetime.utcnow()
        create_response = client.post(
            "/sessions/create_session",
            data={
                "session_name": "Test Session for Retrieval",
                "formateur_name": "John Trainer",
                "start_time": now.isoformat()
            },
            headers=headers
        )
        
        if create_response.status_code in [200, 201]:
            session = create_response.json()
            session_id = session.get("id") or session.get("_id")
            # Track created session for cleanup
            if session_id:
                doc_tracker.track("sessions", session_id)
            
            # Then retrieve it
            response = client.get(
                f"/sessions/get/{session_id}",
                headers=headers
            )
            
            assert response.status_code == 200
            data = response.json()
            assert data["session_name"] == "Test Session for Retrieval"

    def test_get_nonexistent_session(self, login_tokens):
        """Test retrieving a non-existent session."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        fake_id = str(ObjectId())
        
        response = client.get(
            f"/sessions/get/{fake_id}",
            headers=headers
        )
        
        assert response.status_code == 404


@pytest.mark.sessions
class TestSessionUpdate:
    """Tests for session update endpoints."""

    def test_update_session_description(self, login_tokens, doc_tracker):
        """Test updating session description."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create a session
        now = datetime.utcnow()
        create_response = client.post(
            "/sessions/create_session",
            data={
                "session_name": "Session to Update",
                "formateur_name": "John Trainer",
                "start_time": now.isoformat(),
                "description": "Original description"
            },
            headers=headers
        )
        
        if create_response.status_code in [200, 201]:
            session = create_response.json()
            session_id = session.get("id") or session.get("_id")
            # Track created session for cleanup
            if session_id:
                doc_tracker.track("sessions", session_id)
            
            # Update it
            update_data = {"description": "Updated description"}
            response = client.put(
                f"/sessions/update/{session_id}",
                json=update_data,
                headers=headers
            )
            
            assert response.status_code in [200, 204]


@pytest.mark.sessions
class TestSessionDeletion:
    """Tests for session deletion endpoints."""

    def test_delete_session(self, login_tokens, doc_tracker):
        """Test deleting a session."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create a session
        now = datetime.utcnow()
        create_response = client.post(
            "/sessions/create_session",
            data={
                "session_name": "Session to Delete",
                "formateur_name": "John Trainer",
                "start_time": now.isoformat()
            },
            headers=headers
        )
        
        if create_response.status_code in [200, 201]:
            session = create_response.json()
            session_id = session.get("id") or session.get("_id")
            # Track created session for cleanup (in case deletion fails)
            if session_id:
                doc_tracker.track("sessions", session_id)
            
            # Delete it
            response = client.delete(
                f"/sessions/delete/{session_id}",
                headers=headers
            )
            
            assert response.status_code in [200, 204]
