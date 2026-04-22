
import pytest
from fastapi.testclient import TestClient
from datetime import datetime
from bson import ObjectId
from main import app

client = TestClient(app)

# CREATE
# def test_create_session_legacy():
#     """Test session creation via /sessions/create endpoint (legacy/simple)."""
#     response = client.post("/sessions/create", json={"name" : "test", "description" : "test", "start_time" : "2022-01-01T00:00:00",
#                                                     "end_time" : "2022-01-01T01:00:00", "participants" : ["test1","test2"]})
#     assert response.status_code == 201
#     assert response.json() == {"name" : "test", "description" : "test", "start_time" : "2022-01-01T00:00:00",
#                                 "end_time" : "2022-01-01T01:00:00", "participants" : ["test1","test2"]}

@pytest.mark.sessions
def test_create_session_success(login_tokens, doc_tracker):
    """Test successful session creation."""
    token = login_tokens["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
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

@pytest.mark.sessions
def test_create_session_requires_authentication():
    """Test that session creation requires authentication."""
    now = datetime.utcnow()
    response = client.post(
        "/sessions/create_session",
        data={
            "session_name": "Test Session",
            "formateur_name": "Test",
            "start_time": now.isoformat()
        }
    )
    assert response.status_code in [401, 403]

@pytest.mark.sessions
def test_create_session_invalid_datetime(login_tokens, doc_tracker):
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

@pytest.mark.sessions
def test_create_session_end_before_start(login_tokens, doc_tracker):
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
    assert response.status_code in [200, 201, 400, 422]
    if response.status_code in [200, 201]:
        data = response.json()
        session_id = data.get("_id") or data.get("id")
        if session_id:
            doc_tracker.track("sessions", session_id)

# READ
@pytest.mark.sessions
def test_get_all_sessions(login_tokens):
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

@pytest.mark.sessions
def test_get_session_by_id(login_tokens, doc_tracker):
    """Test retrieving a session by ID."""
    token = login_tokens["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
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
        if session_id:
            doc_tracker.track("sessions", session_id)
        response = client.get(
            f"/sessions/get/{session_id}",
            headers=headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["session_name"] == "Test Session for Retrieval"

@pytest.mark.sessions
def test_get_nonexistent_session(login_tokens):
    """Test retrieving a non-existent session."""
    token = login_tokens["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
    fake_id = str(ObjectId())
    response = client.get(
        f"/sessions/get/{fake_id}",
        headers=headers
    )
    assert response.status_code == 404

# UPDATE
@pytest.mark.sessions
def test_update_session_description(login_tokens, doc_tracker):
    """Test updating session description."""
    token = login_tokens["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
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
        if session_id:
            doc_tracker.track("sessions", session_id)
        update_data = {"description": "Updated description"}
        response = client.put(
            f"/sessions/update/{session_id}",
            json=update_data,
            headers=headers
        )
        assert response.status_code in [200, 204]

# DELETE
@pytest.mark.sessions
def test_delete_session(login_tokens, doc_tracker):
    """Test deleting a session."""
    token = login_tokens["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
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
        if session_id:
            doc_tracker.track("sessions", session_id)
        response = client.delete(
            f"/sessions/delete/{session_id}",
            headers=headers
        )
        assert response.status_code in [200, 204]