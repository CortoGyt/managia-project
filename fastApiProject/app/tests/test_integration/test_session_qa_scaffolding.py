"""
QA Fixture: Session Visibility Test Data

Tests sidebar model-based gating across Admin and Formateur roles with 4 allocation states:
  1. Zero models allocated
  2. Partial (text-only) models
  3. Full allocation (text + image + video)
  4. Expired session (end_time < now, tests time-based visibility)

Does NOT test model revocation (immutable post-creation per current architecture).
Does test whether expired sessions appear in model-rights resolver output.

Usage:
  @pytest.mark.sessions
  def test_admin_menu_visibility(client, login_tokens, session_qa_visibility_data):
      admin_sessions = session_qa_visibility_data["admin"]
      # admin_sessions["zero"], admin_sessions["partial"], admin_sessions["full"], admin_sessions["expired"]
"""


import pytest

# ============================================================================
# SMOKE TEST
# ============================================================================

@pytest.mark.sessions
def test_session_qa_visibility_data_fixture_smoke(session_qa_visibility_data):
    """
    Smoke test: Verify session_qa_visibility_data fixture returns expected structure.

    Validates:
    - Returns dict with 5 top-level keys: admin, formateur, model_ids, user_ids, query_timestamps
    - admin/formateur each have 4 state keys: zero, partial, full, expired
    - All session IDs are strings
    - model_ids has text/image/video keys with list values
    - user_ids has admin/formateur string keys
    - query_timestamps has 4 state keys with ISO-8601 timestamp strings
    """
    # Validate top-level structure
    assert isinstance(session_qa_visibility_data, dict), "Fixture should return dict"
    assert "admin" in session_qa_visibility_data, "Missing 'admin' key"
    assert "formateur" in session_qa_visibility_data, "Missing 'formateur' key"
    assert "model_ids" in session_qa_visibility_data, "Missing 'model_ids' key"
    assert "user_ids" in session_qa_visibility_data, "Missing 'user_ids' key"
    assert "query_timestamps" in session_qa_visibility_data, "Missing 'query_timestamps' key"

    # Validate admin sessions
    admin_sessions = session_qa_visibility_data["admin"]
    assert isinstance(admin_sessions, dict), "admin should be dict"
    assert len(admin_sessions) == 4, f"Expected 4 admin states, got {len(admin_sessions)}"
    for state in ["zero", "partial", "full", "expired"]:
        assert state in admin_sessions, f"Missing admin state: {state}"
        assert isinstance(admin_sessions[state], str), f"Admin session ID should be string, got {type(admin_sessions[state])}"

    # Validate formateur sessions
    formateur_sessions = session_qa_visibility_data["formateur"]
    assert isinstance(formateur_sessions, dict), "formateur should be dict"
    assert len(formateur_sessions) == 4, f"Expected 4 formateur states, got {len(formateur_sessions)}"
    for state in ["zero", "partial", "full", "expired"]:
        assert state in formateur_sessions, f"Missing formateur state: {state}"
        assert isinstance(formateur_sessions[state], str), f"Formateur session ID should be string, got {type(formateur_sessions[state])}"

    # Validate model_ids structure
    model_ids = session_qa_visibility_data["model_ids"]
    assert isinstance(model_ids, dict), "model_ids should be dict"
    for model_type in ["text", "image", "video"]:
        assert model_type in model_ids, f"Missing model type: {model_type}"
        assert isinstance(model_ids[model_type], list), f"model_ids[{model_type}] should be list"

    # Validate user_ids structure
    user_ids = session_qa_visibility_data["user_ids"]
    assert isinstance(user_ids, dict), "user_ids should be dict"
    assert "admin" in user_ids, "Missing user_ids['admin']"
    assert "formateur" in user_ids, "Missing user_ids['formateur']"
    assert isinstance(user_ids["admin"], str), "user_ids['admin'] should be string"
    assert isinstance(user_ids["formateur"], str), "user_ids['formateur'] should be string"

    # Validate query_timestamps structure (NEW)
    query_timestamps = session_qa_visibility_data["query_timestamps"]
    assert isinstance(query_timestamps, dict), "query_timestamps should be dict"
    assert len(query_timestamps) == 4, f"Expected 4 timestamps, got {len(query_timestamps)}"
    for state in ["zero", "partial", "full", "expired"]:
        assert state in query_timestamps, f"Missing query_timestamp for state: {state}"
        assert isinstance(query_timestamps[state], str), f"query_timestamps[{state}] should be ISO-8601 string"

    print("\n[OK] SMOKE TEST PASSED: session_qa_visibility_data fixture structure valid (with staggered timestamps)")
