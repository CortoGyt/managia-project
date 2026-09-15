"""
Pytest fixtures for integration tests.
Provides fixtures for email testing and EdenAI mocking.
Also imports endpoint fixtures that integration tests may use.
"""

import os
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from bson import ObjectId

from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.core.security import hash_password

logger = get_logger(__name__)

# Redefine constants for integration test independence
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ID_GROUPE_TEST = ObjectId()


# ============================================================================
# EMAIL TESTING FIXTURE
# ============================================================================

@pytest.fixture(scope="session")
def test_email():
    """Email fixture for integration tests that send real emails."""
    email = os.getenv("TEST_EMAIL")
    if email:
        return email

    # If SES configured, provide sensible default so tests can run with a
    # known test address. Only do this when AWS creds present to avoid
    # accidental external sends during local dev without provider.
    if os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY") and os.getenv("AWS_REGION"):
        default = os.getenv("SUPERADMIN_EMAIL") or "gayetcorto909@gmail.com"
        os.environ["TEST_EMAIL"] = default
        return default

    pytest.skip("TEST_EMAIL not set for mail integration tests")


# ============================================================================
# EDENAI MOCKING FIXTURE
# ============================================================================

@pytest.fixture
def mock_edenai(monkeypatch):
    """Mock EdenAI to prevent real API calls and credit usage.

    Usage: Add 'mock_edenai' as a fixture parameter to any test that needs it.
    """

    # Mock response from EdenAI
    mock_response = {
        "openai": {
            "generated_text": "Mock response from OpenAI",
            "status": "success",
            "usage": {"total_tokens": 10},
            "cost": 0.0
        }
    }

    # Create async mock for edenai_post_with_retry
    async_mock = AsyncMock(return_value=mock_response)

    # Patch the function at the module level where it's imported
    try:
        from fastApiProject.app.connector import eden_client
        monkeypatch.setattr(
            eden_client,
            "edenai_post_with_retry",
            async_mock,
            raising=False
        )
    except ImportError:
        pass

    yield async_mock


# ============================================================================
# ENDPOINT FIXTURES (integration tests use these too)
# ============================================================================

@pytest.fixture(autouse=True)
def _mock_mail_send(monkeypatch, request):
    """Autouse fixture to mock MailService.send_invite in endpoint tests.

    Exceptions: tests that specifically verify `MailService` behavior (files
    named `test_mailer_unit.py` or `test_mailer_unit_from_unit_tests.py`) must
    run the real implementation, so we skip the monkeypatch for them.
    """
    skip_modules = ("test_mailer_unit.py", "test_mailer_unit_from_unit_tests.py")
    # Prefer a filesystem path check (more robust than nodeid string matching)
    fspath = None
    try:
        fspath = getattr(request, "fspath", None) or getattr(request, "node", None) and getattr(request.node, "fspath", None)
    except Exception:  # noqa: BLE001
        fspath = None
    basename = os.path.basename(str(fspath)) if fspath else ""
    if basename in skip_modules:
        # do not mock in mailer unit tests
        yield
        return

    try:
        from app.services.mail_service import MailService

        def _fake_send_invite(self, email: str, session_name: str):
            return {"mail_response": {"mock": True, "to": email}}

        monkeypatch.setattr(MailService, "send_invite", _fake_send_invite)
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Could not mock MailService.send_invite: {e}")
    yield


@pytest.fixture
def superadmin_credentials():
    """Provides default superadmin credentials."""
    return {
        "email": "test.superadmin@test.com",
        "password": "testtest"  # pragma: allowlist secret
    }


@pytest.fixture
def formateur_credentials():
    """Provides default formateur credentials."""
    return {
        "email": "test.formateur@test.com",
        "password": "testtest"  # pragma: allowlist secret
    }


@pytest.fixture
def org_id_str():
    """Return test organization ID as a string (for endpoint tests)."""
    return str(ID_ORG_TEST)


@pytest.fixture
def db_user_factory(mongo_access, doc_tracker):
    """Factory to create test users in MongoDB, auto-cleaned up after test."""
    def _create_user(email=None, roles=None, password="TestPassword123!", matricule=None, **kwargs):  # pragma: allowlist secret
        email = email or f"testuser.{ObjectId()}@test.com"
        roles = roles or ["Formé"]
        matricule = matricule or f"TEST-{ObjectId()}"

        user_data = {
            "email": email,
            "nom": "Test",
            "prenom": "User",
            "hashed_password": hash_password(password),
            "is_active": True,
            "is_configured": True,
            "roles": roles,
            "organization_id": ID_ORG_TEST,
            "matricule": matricule,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.users_collection.insert_one(user_data)
        doc_tracker.track("users", result.inserted_id)  # Enable auto-cleanup!

        # Return the inserted document with ObjectId as-is (caller serializes if needed)
        return mongo_access.users_collection.find_one({"_id": result.inserted_id})

    return _create_user


@pytest.fixture
def db_organisme_factory(mongo_access, doc_tracker):
    """Factory to create test organismes in MongoDB, auto-cleaned up after test."""
    def _create_organisme(nom=None, org_code=None, **kwargs):
        nom = nom or f"Test Org {ObjectId()}"
        org_code = org_code or "TESTORG"

        organisme_data = {
            "nom": nom,
            "adresse": "1 Test Street",
            "ville": "Test City",
            "code_postal": "00000",
            "contact": "test@test.org",
            "org_code": org_code,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.organismes_collection.insert_one(organisme_data)
        doc_tracker.track("organismes", result.inserted_id)  # Enable auto-cleanup!

        # Return the inserted document with ObjectId as-is
        return mongo_access.organismes_collection.find_one({"_id": result.inserted_id})

    return _create_organisme


@pytest.fixture
def db_group_factory(mongo_access, doc_tracker):
    """Factory to create test groups in MongoDB, auto-cleaned up after test."""
    def _create_group(name=None, organism_id=None, **kwargs):
        name = name or f"test-group-{ObjectId()}"
        organism_id = organism_id or ID_ORG_TEST

        group_data = {
            "name": name,
            "organism_id": organism_id,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.group_collection.insert_one(group_data)
        doc_tracker.track("group", result.inserted_id)  # Enable auto-cleanup!

        # Return the inserted document with ObjectId as-is
        return mongo_access.group_collection.find_one({"_id": result.inserted_id})

    return _create_group


@pytest.fixture
def db_session_factory(mongo_access, doc_tracker):
    """Factory to create test sessions in MongoDB, auto-cleaned up after test."""
    def _create_session(name=None, organism_id=None, **kwargs):
        name = name or f"test-session-{ObjectId()}"
        organism_id = organism_id or ID_ORG_TEST

        session_data = {
            "name": name,
            "organism_id": organism_id,
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            **kwargs
        }

        result = mongo_access.sessions_collection.insert_one(session_data)
        doc_tracker.track("sessions", result.inserted_id)  # Enable auto-cleanup! (use 'sessions' not 'session')

        # Return the inserted document with ObjectId as-is
        return mongo_access.sessions_collection.find_one({"_id": result.inserted_id})

    return _create_session


# ============================================================================
# AUTH HEADER FIXTURES (also needed by integration tests)
# ============================================================================

@pytest.fixture
def superadmin_headers(login_tokens):
    """Get auth headers for superadmin user with organization context (Option C)."""
    token = login_tokens.get("superadmin")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


@pytest.fixture
def admin_headers(login_tokens):
    """Get auth headers for admin user with organization context (Option C)."""
    token = login_tokens.get("admin")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


@pytest.fixture
def formateur_headers(login_tokens):
    """Get auth headers for formateur user with organization context (Option C)."""
    token = login_tokens.get("formateur")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


@pytest.fixture
def student_headers(login_tokens):
    token = login_tokens.get("student")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


@pytest.fixture
def headers_superadmin(login_tokens):
    return {"Authorization": f"Bearer {login_tokens.get('superadmin')}"}


# ============================================================================
# AUTHENTICATED CLIENT FIXTURES (also needed by integration tests)
# ============================================================================

@pytest.fixture
def authenticated_client(client, admin_headers):
    """Return the test client with admin auth headers pre-applied."""
    client.headers.update(admin_headers)
    return client


@pytest.fixture
def authenticated_superadmin_client(client, superadmin_headers):
    """Return the test client with superadmin auth headers pre-applied."""
    client.headers.update(superadmin_headers)
    return client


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
            models_by_type[model_type].append(model["model_id"])

    # Fallback: if no active models, create minimal test models for this fixture
    if not any(models_by_type.values()):
        test_models = [
            {
                "model_id": "test-text-1",
                "provider": "test",
                "type": "text",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "model_id": "test-image-1",
                "provider": "test",
                "type": "image",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "model_id": "test-video-1",
                "provider": "test",
                "type": "video",
                "is_active": True,
                "created_at": datetime.now(timezone.utc)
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
            "created_at": datetime.now(timezone.utc)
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
            "created_at": datetime.now(timezone.utc)
        }
        result = mongo_access.users_collection.insert_one(formateur_data)
        doc_tracker.track("users", result.inserted_id)
        formateur_user = mongo_access.users_collection.find_one({"_id": result.inserted_id})

    admin_id = str(admin_user["_id"])
    formateur_id = str(formateur_user["_id"])

    # Add both users to the group's membres list for session access
    mongo_access.group_collection.update_one(
        {"_id": ID_GROUPE_TEST},
        {
            "$setOnInsert": {
                "_id": ID_GROUPE_TEST,
                "name": "qa-visibility-test-group",
                "organism_id": ID_ORG_TEST,
                "created_at": datetime.now(timezone.utc),
            },
            "$push": {"membres": {"$each": [admin_id, formateur_id]}},
        },
        upsert=True,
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
            "created_at": datetime.now(timezone.utc)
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
            "created_at": datetime.now(timezone.utc)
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


@pytest.fixture
def matricule_disambiguation_users(mongo_access, doc_tracker):
    """
    Create 2 test users with identical nom+prenom but different matricules.

    Both are Formateur role in the same org/group, ensuring they appear in
    dropdowns and search results for differentiation testing.

    Returns:
        tuple: (user1_doc, user2_doc) where each is the full MongoDB document
               including _id (ObjectId), email, nom, prenom, matricule, etc.
    """

    # ========================================================================
    # STEP 1: Create User 1
    # ========================================================================

    user1_data = {
        "email": "qa.jean.dupont.001@test.com",
        "nom": "Dupont",
        "prenom": "Jean",
        "matricule": "TEST-FO-DUP-001",
        "roles": ["Formateur"],
        "organism_id": ObjectId(ID_ORG_TEST),
        "group_id": ObjectId(ID_GROUPE_TEST),
        "hashed_password": hash_password("TestPassword123!"),  # pragma: allowlist secret
        "is_active": True,
        "is_configured": True,
        "created_at": datetime.now(timezone.utc)
    }

    result1 = mongo_access.users_collection.insert_one(user1_data)
    doc_tracker.track("users", result1.inserted_id)
    user1_doc = mongo_access.users_collection.find_one({"_id": result1.inserted_id})

    # ========================================================================
    # STEP 2: Create User 2 (identical name, different matricule)
    # ========================================================================

    user2_data = {
        "email": "qa.jean.dupont.002@test.com",
        "nom": "Dupont",
        "prenom": "Jean",
        "matricule": "TEST-FO-DUP-002",
        "roles": ["Formateur"],
        "organism_id": ObjectId(ID_ORG_TEST),
        "group_id": ObjectId(ID_GROUPE_TEST),
        "hashed_password": hash_password("TestPassword123!"),  # pragma: allowlist secret
        "is_active": True,
        "is_configured": True,
        "created_at": datetime.now(timezone.utc)
    }

    result2 = mongo_access.users_collection.insert_one(user2_data)
    doc_tracker.track("users", result2.inserted_id)
    user2_doc = mongo_access.users_collection.find_one({"_id": result2.inserted_id})

    # ========================================================================
    # STEP 3: Return both documents
    # ========================================================================

    return (user1_doc, user2_doc)
