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
from datetime import datetime, timezone, timedelta
from bson import ObjectId
from fastApiProject.app.tests.conftest import ID_ORG_TEST, ID_GROUPE_TEST
from fastApiProject.app.core.security import hash_password


@pytest.fixture
def session_qa_visibility_data(mongo_access, doc_tracker, login_tokens):
    """
    Create 8 test sessions (2 users × 4 allocation states) for menu visibility QA.

    Returns:
        dict: {
            "admin": {
                "zero": session_id,
                "partial": session_id,
                "full": session_id,
                "expired": session_id,
            },
            "formateur": {
                "zero": session_id,
                ...
            },
            "model_ids": {
                "text": [id1, id2],
                "image": [id3],
                "video": [id4],
            }
        }
    """

    # ========================================================================
    # STEP 1: Query real models from models_config by type
    # ========================================================================

    models_by_type = {
        "text": [],
        "image": [],
        "video": [],
    }

    all_models = list(mongo_access.models_config_collection.find({"is_active": True}))

    for model in all_models:
        model_type = model.get("type")
        if model_type in models_by_type:
            models_by_type[model_type].append(str(model["_id"]))

    # Fallback: if no active models, create minimal test models for this fixture
    if not any(models_by_type.values()):
        test_models = [
            {
                "model_id": "test-text-1",
                "provider": "test",
                "type": "text",
                "is_active": True,
                "created_at": datetime.utcnow()
            },
            {
                "model_id": "test-image-1",
                "provider": "test",
                "type": "image",
                "is_active": True,
                "created_at": datetime.utcnow()
            },
            {
                "model_id": "test-video-1",
                "provider": "test",
                "type": "video",
                "is_active": True,
                "created_at": datetime.utcnow()
            },
        ]
        for model in test_models:
            result = mongo_access.models_config_collection.insert_one(model)
            doc_tracker.track("models_config", result.inserted_id)
            models_by_type[model["type"]].append(str(result.inserted_id))

    # ========================================================================
    # STEP 2: Get or create test users (admin, formateur)
    # ========================================================================

    admin_user = mongo_access.users_collection.find_one({"email": "test.admin@test.com"})
    if not admin_user:
        admin_data = {
            "email": "qa-admin-visibility@test.com",
            "nom": "QA",
            "prenom": "Admin",
            "hashed_password": hash_password("TestPassword123!"),  # pragma: allowlist secret
            "is_active": True,
            "is_configured": True,
            "roles": ["Admin"],
            "organism_id": ObjectId(ID_ORG_TEST),
            "matricule": "QA-ADMIN-001",
            "created_at": datetime.utcnow()
        }
        result = mongo_access.users_collection.insert_one(admin_data)
        doc_tracker.track("users", result.inserted_id)
        admin_user = mongo_access.users_collection.find_one({"_id": result.inserted_id})

    formateur_user = mongo_access.users_collection.find_one({"email": "test.formateur@test.com"})
    if not formateur_user:
        formateur_data = {
            "email": "qa-formateur-visibility@test.com",
            "nom": "QA",
            "prenom": "Formateur",
            "hashed_password": hash_password("TestPassword123!"),  # pragma: allowlist secret
            "is_active": True,
            "is_configured": True,
            "roles": ["Formateur"],
            "organism_id": ObjectId(ID_ORG_TEST),
            "group_id": ObjectId(ID_GROUPE_TEST),
            "matricule": "QA-FORM-001",
            "created_at": datetime.utcnow()
        }
        result = mongo_access.users_collection.insert_one(formateur_data)
        doc_tracker.track("users", result.inserted_id)
        formateur_user = mongo_access.users_collection.find_one({"_id": result.inserted_id})

    admin_id = str(admin_user["_id"])
    formateur_id = str(formateur_user["_id"])

    # Add both users to the group's membres list for session access
    mongo_access.group_collection.update_one(
        {"_id": ID_GROUPE_TEST},
        {"$push": {"membres": {"$each": [admin_id, formateur_id]}}}
    )

    # ========================================================================
    # STEP 3: Define 4 allocation states with STAGGERED time windows
    # ========================================================================
    # CRITICAL: Each state has non-overlapping time windows so that queries
    # at different timestamps isolate behavior per state (not union of overlapping).
    #
    # Example timeline:
    #   now-4h [-----zero-----] now-3h
    #   now-2h [-----partial-----] now-1h
    #   now-30m [-----full-----] now+30m
    #   now-6h [-----expired-----] now-5h (already past at query time "now")
    #
    # Tests query at different timestamps to isolate each state's models.

    now = datetime.now(timezone.utc)

    states = {
        "zero": {
            "model_allocation": [],
            "start_time": now - timedelta(hours=4),
            "end_time": now - timedelta(hours=3),
            "query_timestamp": now - timedelta(hours=3, minutes=30),  # Within [start, end)
            "label": "Zero models allocated"
        },
        "partial": {
            "model_allocation": models_by_type["text"],  # Only text models
            "start_time": now - timedelta(hours=2),
            "end_time": now - timedelta(hours=1),
            "query_timestamp": now - timedelta(hours=1, minutes=30),  # Within [start, end)
            "label": "Partial allocation (text only)"
        },
        "full": {
            "model_allocation": models_by_type["text"] + models_by_type["image"] + models_by_type["video"],
            "start_time": now - timedelta(minutes=30),
            "end_time": now + timedelta(minutes=30),
            "query_timestamp": now,  # Within [start, end), "current" session
            "label": "Full allocation (text + image + video)"
        },
        "expired": {
            "model_allocation": models_by_type["image"] + models_by_type["video"],
            "start_time": now - timedelta(hours=6),
            "end_time": now - timedelta(hours=5),  # Expired: end < now
            "query_timestamp": now - timedelta(hours=4, minutes=30),  # Between expired end (now-5h) and zero start (now-4h), outside all windows
            "label": "Expired session (end_time < now)"
        }
    }

    # ========================================================================
    # STEP 4: Create 8 sessions (2 users × 4 states)
    # ========================================================================

    sessions = {
        "admin": {},
        "formateur": {},
    }

    for state_name, state_config in states.items():
        # Admin session
        admin_session_doc = {
            "session_name": f"QA_Admin_{state_name.upper()}",
            "description": state_config["label"],
            "start_time": state_config["start_time"],
            "end_time": state_config["end_time"],
            "formateur_id": ObjectId(admin_id),  # Self-formateur for simplicity
            "organization_id": ObjectId(ID_ORG_TEST),
            "group_id": ObjectId(ID_GROUPE_TEST),
            "model_allocation": state_config["model_allocation"],
            "status": "active",
            "created_at": datetime.utcnow()
        }
        result = mongo_access.sessions_collection.insert_one(admin_session_doc)
        doc_tracker.track("sessions", result.inserted_id)
        sessions["admin"][state_name] = str(result.inserted_id)

        # Formateur session
        formateur_session_doc = {
            "session_name": f"QA_Formateur_{state_name.upper()}",
            "description": state_config["label"],
            "start_time": state_config["start_time"],
            "end_time": state_config["end_time"],
            "formateur_id": ObjectId(formateur_id),
            "organization_id": ObjectId(ID_ORG_TEST),
            "group_id": ObjectId(ID_GROUPE_TEST),
            "model_allocation": state_config["model_allocation"],
            "status": "active",
            "created_at": datetime.utcnow()
        }
        result = mongo_access.sessions_collection.insert_one(formateur_session_doc)
        doc_tracker.track("sessions", result.inserted_id)
        sessions["formateur"][state_name] = str(result.inserted_id)

    # ========================================================================
    # STEP 5: Return fixture data with query timestamps for test isolation
    # ========================================================================

    # Extract query timestamps for each state
    query_timestamps = {state_name: state_config["query_timestamp"].isoformat()
                        for state_name, state_config in states.items()}

    return {
        "admin": sessions["admin"],
        "formateur": sessions["formateur"],
        "model_ids": models_by_type,
        "user_ids": {
            "admin": admin_id,
            "formateur": formateur_id,
        },
        "query_timestamps": query_timestamps,  # ISO-8601 strings for each state
    }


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
