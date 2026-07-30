"""
Pytest fixtures for integration tests.
Provides fixtures for email testing and EdenAI mocking.
Also imports endpoint fixtures that integration tests may use.
"""

import pytest
import os
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timezone
from bson import ObjectId
from starlette.testclient import TestClient
from fastApiProject.app.core.security import hash_password
from fastApiProject.app.core.logger import get_logger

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
    except Exception:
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
    except Exception:
        pass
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
            "created_at": datetime.utcnow(),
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
            "created_at": datetime.utcnow(),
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
            "created_at": datetime.utcnow(),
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
            "created_at": datetime.utcnow(),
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
