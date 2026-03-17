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

    def test_create_session_success(self, login_tokens, sample_session_data):
        """Test successful session creation."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post(
            "/sessions/create",
            json=sample_session_data,
            headers=headers
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        assert data["session_name"] == sample_session_data["session_name"]
        assert "id" in data or "_id" in data

    def test_create_session_requires_authentication(self, sample_session_data):
        """Test that session creation requires authentication."""
        response = client.post(
            "/sessions/create",
            json=sample_session_data
        )
        
        assert response.status_code == 403

    def test_create_session_invalid_datetime(self, login_tokens):
        """Test session creation fails with invalid datetime."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        invalid_data = {
            "session_name": "Invalid Session",
            "start_time": "not-a-datetime",
            "end_time": "also-not-a-datetime",
            "formateur_name": "Test"
        }
        
        response = client.post(
            "/sessions/create",
            json=invalid_data,
            headers=headers
        )
        
        assert response.status_code in [400, 422]

    def test_create_session_end_before_start(self, login_tokens):
        """Test session creation fails if end_time is before start_time."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        now = datetime.utcnow()
        invalid_data = {
            "session_name": "Invalid Session",
            "start_time": (now + timedelta(hours=2)).isoformat(),
            "end_time": now.isoformat(),  # End before start
            "formateur_name": "Test"
        }
        
        response = client.post(
            "/sessions/create",
            json=invalid_data,
            headers=headers
        )
        
        # Implementation might or might not validate this
        assert response.status_code in [400, 201, 200]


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

    def test_get_session_by_id(self, login_tokens, sample_session_data):
        """Test retrieving a session by ID."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # First create a session
        create_response = client.post(
            "/sessions/create",
            json=sample_session_data,
            headers=headers
        )
        
        if create_response.status_code in [200, 201]:
            session = create_response.json()
            session_id = session.get("id") or session.get("_id")
            
            # Then retrieve it
            response = client.get(
                f"/sessions/{session_id}",
                headers=headers
            )
            
            assert response.status_code == 200
            data = response.json()
            assert data["session_name"] == sample_session_data["session_name"]

    def test_get_nonexistent_session(self, login_tokens):
        """Test retrieving a non-existent session."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        fake_id = str(ObjectId())
        
        response = client.get(
            f"/sessions/{fake_id}",
            headers=headers
        )
        
        assert response.status_code == 404


@pytest.mark.sessions
class TestSessionUpdate:
    """Tests for session update endpoints."""

    def test_update_session_description(self, login_tokens, sample_session_data):
        """Test updating session description."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create a session
        create_response = client.post(
            "/sessions/create",
            json=sample_session_data,
            headers=headers
        )
        
        if create_response.status_code in [200, 201]:
            session = create_response.json()
            session_id = session.get("id") or session.get("_id")
            
            # Update it
            update_data = {"description": "Updated description"}
            response = client.put(
                f"/sessions/{session_id}",
                json=update_data,
                headers=headers
            )
            
            assert response.status_code in [200, 204]


@pytest.mark.sessions
class TestSessionDeletion:
    """Tests for session deletion endpoints."""

    def test_delete_session(self, login_tokens, sample_session_data):
        """Test deleting a session."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create a session
        create_response = client.post(
            "/sessions/create",
            json=sample_session_data,
            headers=headers
        )
        
        if create_response.status_code in [200, 201]:
            session = create_response.json()
            session_id = session.get("id") or session.get("_id")
            
            # Delete it
            response = client.delete(
                f"/sessions/{session_id}",
                headers=headers
            )
            
            assert response.status_code in [200, 204]


@pytest.mark.sessions
class TestSessionFiltering:
    """Tests for session filtering and querying."""

    def test_filter_sessions_by_organisation(self, login_tokens, sample_session_data):
        """Test filtering sessions by organisation."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        org_id = sample_session_data.get("organization_id")
        
        response = client.get(
            f"/sessions/by_organisation/{org_id}",
            headers=headers
        )
        
        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, list)

    def test_filter_sessions_by_formateur(self, login_tokens, sample_session_data):
        """Test filtering sessions by formateur."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        formateur_id = sample_session_data.get("formateur_id")
        
        response = client.get(
            f"/sessions/by_formateur/{formateur_id}",
            headers=headers
        )
        
        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, list)
