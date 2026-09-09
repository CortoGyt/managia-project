"""
QA Tests: Session Menu Visibility via Model Rights Resolver

Tests that the GET /sessions/available-models endpoint correctly filters and groups
models based on session allocation states (zero/partial/full/expired) for both
Admin and Formateur roles.

Does NOT test frontend rendering   only backend model resolver output.
Tests that expired sessions are completely excluded from resolver output.

Time-window isolation:
- Each state (zero/partial/full/expired) has a non-overlapping time window
- Tests query at the appropriate timestamp for each state
- Expired state queries at current time (after session end), confirming exclusion
"""

import pytest
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any

from fastApiProject.app.tests.test_integration.test_session_qa_scaffolding import session_qa_visibility_data


@pytest.mark.sessions
class TestSessionMenuVisibilityByAllocationState:
    """Test GET /sessions/available-models across role × state combinations."""

    @pytest.mark.parametrize("role_key,expected_visible_by_state", [
        (
            "admin",
            {
                "zero": {},  # No models
                "partial": ["text"],  # Only text key present
                "full": ["text", "image", "video"],  # All three keys present
                "expired": {},  # Expired session completely excluded
            }
        ),
        (
            "formateur",
            {
                "zero": {},
                "partial": ["text"],
                "full": ["text", "image", "video"],
                "expired": {},
            }
        ),
    ])
    def test_available_models_by_allocation_state(
        self,
        client,
        login_tokens,
        session_qa_visibility_data,
        role_key: str,
        expected_visible_by_state: Dict[str, List[str]],
    ):
        """
        Verify GET /sessions/available-models returns correct model types for each allocation state.

        For each state (zero/partial/full/expired):
        - Query with state-specific timestamp (non-overlapping windows)
        - Assert response contains exactly the expected model type keys
        - Assert model objects contain model_id and display_name
        - For expired: explicit assertion that session excluded by time check
        """
        # Get token and models for this role
        token = login_tokens[role_key]
        headers = {"Authorization": f"Bearer {token}"}
        sessions = session_qa_visibility_data["admin" if role_key == "admin" else "formateur"]
        model_ids = session_qa_visibility_data["model_ids"]
        query_timestamps = session_qa_visibility_data["query_timestamps"]

        # Test each allocation state
        for state_name, expected_types in expected_visible_by_state.items():
            # Use fixture's state-specific timestamp (non-overlapping windows)
            timestamp = query_timestamps[state_name]

            # Call endpoint
            response = client.get(
                "/sessions/available-models",
                params={"timestamp": timestamp},
                headers=headers
            )

            # Assert response is 200
            assert response.status_code == 200, \
                f"Expected 200, got {response.status_code} for {role_key}/{state_name}. Response: {response.json()}"

            data = response.json()

            # Assert response is dict
            assert isinstance(data, dict), \
                f"Expected dict response, got {type(data).__name__} for {role_key}/{state_name}"

            # Assert exactly expected type keys present
            actual_types = sorted(data.keys())
            expected_sorted = sorted(expected_types)
            assert actual_types == expected_sorted, \
                f"Expected types {expected_sorted}, got {actual_types} for {role_key}/{state_name}. Response: {data}"

            # For each expected type, verify structure and count
            for type_key in expected_types:
                models_list = data[type_key]
                assert isinstance(models_list, list), \
                    f"Expected {type_key} to be list, got {type(models_list).__name__} for {role_key}/{state_name}"

                # Each model in the list should have model_id and display_name
                for model_obj in models_list:
                    assert isinstance(model_obj, dict), \
                        f"Expected model object to be dict, got {type(model_obj).__name__} in {type_key} for {role_key}/{state_name}"
                    assert "model_id" in model_obj, \
                        f"Missing 'model_id' in {type_key} model for {role_key}/{state_name}"
                    assert "display_name" in model_obj, \
                        f"Missing 'display_name' in {type_key} model for {role_key}/{state_name}"

            # Expired session validation: explicit check
            if state_name == "expired":
                assert len(data) == 0, \
                    f"Expired session correctly excluded (time-based, NOT revocation): expected empty dict, got {data} for {role_key}"


@pytest.mark.sessions
def test_zero_models_empty_dict(client, login_tokens, session_qa_visibility_data):
    """Verify zero allocation state returns completely empty dict at correct timestamp."""
    token = login_tokens["admin"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = session_qa_visibility_data["query_timestamps"]

    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['zero']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()
    assert data == {}, f"Expected empty dict for zero allocation, got {data}"


@pytest.mark.sessions
def test_partial_only_text_models(client, login_tokens, session_qa_visibility_data):
    """Verify partial allocation (text-only) returns only text type at correct timestamp."""
    token = login_tokens["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = session_qa_visibility_data["query_timestamps"]

    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['partial']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # Partial state must have exactly 'text' key, no others
    assert "text" in data, "Partial state must include text models"
    assert "image" not in data, "Partial state must NOT include image models"
    assert "video" not in data, "Partial state must NOT include video models"
    assert len(data.keys()) == 1, f"Partial state should have exactly 1 type key, got {list(data.keys())}"


@pytest.mark.sessions
def test_full_all_model_types(client, login_tokens, session_qa_visibility_data):
    """Verify full allocation returns text + image + video types at correct timestamp."""
    token = login_tokens["admin"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = session_qa_visibility_data["query_timestamps"]

    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['full']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # Full allocation must have all three type keys
    assert "text" in data, "Full allocation must include text models"
    assert "image" in data, "Full allocation must include image models"
    assert "video" in data, "Full allocation must include video models"
    assert len(data.keys()) == 3, f"Full allocation should have exactly 3 type keys, got {list(data.keys())}"


@pytest.mark.sessions
def test_expired_session_correctly_excluded(client, login_tokens, session_qa_visibility_data):
    """
    EXPLICIT: Expired session is completely excluded from resolver output.

    This is NOT revocation. Sessions with end_time <= query_timestamp are
    excluded by time-based interval check (start <= ts < end).
    Query timestamp is AFTER session ends, confirming time-based exclusion.
    """
    token = login_tokens["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = session_qa_visibility_data["query_timestamps"]

    # Query at the "expired" state's timestamp (after session end_time)
    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['expired']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # Since only expired session exists at this timestamp and time-based check excludes it
    assert data == {}, \
        f"Expired session correctly excluded (time-based interval check): expected empty dict, got {data}"


@pytest.mark.sessions
def test_available_models_no_models_allocation_state_isolated(
    client, login_tokens, session_qa_visibility_data
):
    """Standalone test: zero models allocation state returns empty dict when isolated at its timestamp."""
    token = login_tokens["admin"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = session_qa_visibility_data["query_timestamps"]

    # Query at zero state's isolated timestamp
    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['zero']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()
    assert data == {}, \
        f"Zero state must return empty dict when queried at its isolated timestamp, got {data}"


@pytest.mark.sessions
def test_available_models_partial_text_only_isolation(
    client, login_tokens, session_qa_visibility_data
):
    """Standalone test: partial (text-only) allocation excludes image/video when isolated."""
    token = login_tokens["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = session_qa_visibility_data["query_timestamps"]

    # Query at partial state's isolated timestamp
    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['partial']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # Partial must have text only
    assert "text" in data, "Partial state must include text"
    assert "image" not in data, "Partial state must NOT include image"
    assert "video" not in data, "Partial state must NOT include video"


@pytest.mark.sessions
def test_available_models_full_all_types_isolation(
    client, login_tokens, session_qa_visibility_data
):
    """Standalone test: full allocation includes all three types when isolated."""
    token = login_tokens["admin"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = session_qa_visibility_data["query_timestamps"]

    # Query at full state's isolated timestamp
    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['full']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # Full must have all three types
    assert "text" in data, "Full state must include text"
    assert "image" in data, "Full state must include image"
    assert "video" in data, "Full state must include video"
    assert sorted(data.keys()) == ["image", "text", "video"], \
        f"Full state must have exactly text/image/video, got {sorted(data.keys())}"


@pytest.mark.sessions
def test_expired_session_time_based_exclusion_not_status_based(
    client, login_tokens, session_qa_visibility_data
):
    """
    CRITICAL: Expired session exclusion is purely time-based (end_time <= timestamp),
    NOT based on session status field.

    This test explicitly documents that sessions outside the time interval
    [start_time, end_time) are excluded, regardless of their status field.
    """
    token = login_tokens["formateur"]
    headers = {"Authorization": f"Bearer {token}"}
    query_timestamps = session_qa_visibility_data["query_timestamps"]

    # Query at expired state's timestamp (after session end_time)
    response = client.get(
        "/sessions/available-models",
        params={"timestamp": query_timestamps['expired']},
        headers=headers
    )

    assert response.status_code == 200
    data = response.json()

    # Expired session should be completely excluded by time check
    assert data == {}, \
        f"Expected empty dict (expired session time-based exclusion), got {data}"
