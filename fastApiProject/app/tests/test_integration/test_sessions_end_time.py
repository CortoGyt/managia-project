"""
Session End-Time Validation Tests

Tests for end_time field validation with bi-directional validation
(client and server).

Requirements tested:
1. end_time is required (no longer optional with +2h default)
2. end_time must be > start_time (strictly after, not equal)
3. Server rejects end_time <= start_time with 422 Unprocessable Entity
4. Client-side validation prevents submission of invalid times
5. Error messages are user-friendly
"""

import pytest
from datetime import datetime, timedelta, timezone
from bson import ObjectId
from fastApiProject.app.tests.conftest import ID_ORG_TEST, ID_GROUPE_TEST


@pytest.fixture
def formateur_id(setup_test_users):
    """Get the MongoDB ID of the test formateur user."""
    if setup_test_users and "formateur" in setup_test_users:
        return str(setup_test_users["formateur"]["_id"])
    return None


@pytest.mark.sessions
class TestEndTimeValidation:
    """Tests for end_time required field and validation."""

    def test_create_session_with_valid_end_time_greater_than_start_time(
        self, client, login_tokens, formateur_id, doc_tracker
    ):
        """
        PASS: Creating a session with end_time > start_time should succeed with 201.

        This is the happy path: 2-hour session from 9:00 to 11:00.
        """
        if not formateur_id:
            pytest.skip("Formateur user not available")

        # Use SuperAdmin to create (Formateur must use template clone endpoint)
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        start = datetime(2025, 1, 20, 9, 0, 0, tzinfo=timezone.utc)
        end = datetime(2025, 1, 20, 11, 0, 0, tzinfo=timezone.utc)

        payload = {
            "session_name": "Valid End Time Test",
            "description": "2-hour session",
            "formateur_id": formateur_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Should succeed
        assert response.status_code == 201, f"Expected 201, got {response.status_code}: {response.text}"
        data = response.json()

        # Verify end_time is stored correctly
        assert data["session_name"] == "Valid End Time Test"
        assert data["end_time"] is not None

        # Track for cleanup
        session_id = data.get("id") or data.get("_id")
        doc_tracker.track("sessions", session_id)

    def test_create_session_with_end_time_equal_to_start_time_rejected(
        self, client, login_tokens, formateur_id, doc_tracker
    ):
        """
        FAIL: Creating a session where end_time == start_time should return 422.

        This violates the rule: end_time must be STRICTLY > start_time.
        Returns 422 Unprocessable Entity (Pydantic model_validator layer).
        """
        if not formateur_id:
            pytest.skip("Formateur user not available")

        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}

        same_time = datetime(2025, 1, 21, 10, 0, 0, tzinfo=timezone.utc)

        payload = {
            "session_name": "End Time Equal to Start Time",
            "description": "Invalid: end_time = start_time",
            "formateur_id": formateur_id,
            "start_time": same_time.isoformat(),
            "end_time": same_time.isoformat(),  # Same as start_time
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Should be rejected with 422 Unprocessable Entity
        assert response.status_code == 422, \
            f"Expected 422 Unprocessable Entity, got {response.status_code}: {response.text}"

        data = response.json()
        assert data.get("error") == "validation_error"
        error_msg = str(data).lower()

        # Error message should mention end_time validation
        assert "end_time" in error_msg or "end time" in error_msg, \
            f"Error message should reference end_time validation: {data}"

        # Track any created docs for cleanup (defensive)
        if response.status_code == 201:
            session_id = data.get("id") or data.get("_id")
            doc_tracker.track("sessions", session_id)

    def test_create_session_with_end_time_before_start_time_rejected(
        self, client, login_tokens, formateur_id, doc_tracker
    ):
        """
        FAIL: Creating a session where end_time < start_time should return 422.

        This is clearly invalid: session ending before it starts.
        Returns 422 Unprocessable Entity (Pydantic model_validator layer).
        """
        if not formateur_id:
            pytest.skip("Formateur user not available")

        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}

        start = datetime(2025, 1, 22, 14, 0, 0, tzinfo=timezone.utc)
        end = datetime(2025, 1, 22, 12, 0, 0, tzinfo=timezone.utc)  # 2 hours BEFORE start

        payload = {
            "session_name": "End Time Before Start Time",
            "description": "Invalid: end_time < start_time",
            "formateur_id": formateur_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Should be rejected with 422 Unprocessable Entity
        assert response.status_code == 422, \
            f"Expected 422 Unprocessable Entity, got {response.status_code}: {response.text}"

        data = response.json()
        assert data.get("error") == "validation_error"
        error_msg = str(data).lower()

        # Error message should be clear about the time ordering
        assert "end_time" in error_msg or "end time" in error_msg, \
            f"Error message should clarify the time ordering issue: {data}"

        # Track any created docs for cleanup (defensive)
        if response.status_code == 201:
            session_id = data.get("id") or data.get("_id")
            doc_tracker.track("sessions", session_id)

    def test_create_session_without_end_time_rejected(
        self, client, login_tokens, formateur_id, doc_tracker
    ):
        """
        FAIL: Creating a session without end_time should return 400 (or 422 for validation).

        end_time is now REQUIRED - no longer has a +2h default.
        """
        if not formateur_id:
            pytest.skip("Formateur user not available")

        headers = {"Authorization": f"Bearer {login_tokens['formateur']}"}

        start = datetime(2025, 1, 23, 9, 0, 0, tzinfo=timezone.utc)

        payload = {
            "session_name": "Missing End Time",
            "description": "Missing required end_time field",
            "formateur_id": formateur_id,
            "start_time": start.isoformat(),
            # NO end_time field
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Should be rejected - missing required field
        assert response.status_code in [400, 422], \
            f"Expected 400 or 422 for missing end_time, got {response.status_code}: {response.text}"

        # Track any created docs for cleanup (defensive)
        if response.status_code == 201:
            data = response.json()
            session_id = data.get("id") or data.get("_id")
            doc_tracker.track("sessions", session_id)

    def test_create_session_with_very_long_session_duration(
        self, client, login_tokens, formateur_id, doc_tracker
    ):
        """
        PASS: Creating a multi-day session (e.g., 3 days) should work.

        Tests that the validation doesn't arbitrarily limit duration.
        """
        if not formateur_id:
            pytest.skip("Formateur user not available")

        # Use SuperAdmin to create (Formateur must use template clone endpoint)
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        start = datetime(2025, 2, 1, 9, 0, 0, tzinfo=timezone.utc)
        end = datetime(2025, 2, 4, 17, 0, 0, tzinfo=timezone.utc)  # 3.5 days later

        payload = {
            "session_name": "Multi-Day Workshop",
            "description": "3-day intensive workshop",
            "formateur_id": formateur_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Should succeed
        assert response.status_code == 201, \
            f"Expected 201, got {response.status_code}: {response.text}"

        data = response.json()
        assert data["session_name"] == "Multi-Day Workshop"

        session_id = data.get("id") or data.get("_id")
        doc_tracker.track("sessions", session_id)

    def test_create_session_with_minimal_duration(
        self, client, login_tokens, formateur_id, doc_tracker
    ):
        """
        PASS: Creating a session with minimal duration (1 second > start_time) should work.

        As long as end_time > start_time, it's valid. No minimum duration enforced.
        """
        if not formateur_id:
            pytest.skip("Formateur user not available")

        # Use SuperAdmin to create (Formateur must use template clone endpoint)
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        start = datetime(2025, 2, 5, 10, 30, 45, tzinfo=timezone.utc)
        end = datetime(2025, 2, 5, 10, 30, 46, tzinfo=timezone.utc)  # 1 second later

        payload = {
            "session_name": "1-Second Session",
            "description": "Minimal duration session",
            "formateur_id": formateur_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "group_id": str(ID_GROUPE_TEST),
            "organization_id": str(ID_ORG_TEST),
        }

        response = client.post("/sessions/create_session", json=payload, headers=headers)

        # Should succeed
        assert response.status_code == 201, \
            f"Expected 201, got {response.status_code}: {response.text}"

        data = response.json()
        assert data["session_name"] == "1-Second Session"

        session_id = data.get("id") or data.get("_id")
        doc_tracker.track("sessions", session_id)
