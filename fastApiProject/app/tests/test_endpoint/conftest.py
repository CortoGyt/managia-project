"""
Pytest fixtures for endpoint tests.
Provides request/response fixtures, authenticated clients, factories, and CSV test data.
"""

import os
from datetime import datetime, timezone

import pytest
from bson import ObjectId

from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.core.security import hash_password

logger = get_logger(__name__)

# Redefine constants for endpoint test independence
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ID_GROUPE_TEST = ObjectId()


# ============================================================================
# AUTOUSE FIXTURE: Mock mail service for endpoint tests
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


# ============================================================================
# REQUEST/RESPONSE FIXTURES
# ============================================================================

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
def sample_comment_data():
    """Provides sample data for comment tests (French field names kept   API contract)."""
    return {
        "titre": "Test Comment",
        "rating": 5,
        "contenu": "This is a test comment",
        "page_id": "test-page-123"
    }


@pytest.fixture
def sample_prompt_data():
    return {
        "user_prompt": "What is machine learning?",
        "answer": "Machine learning is...",
        "is_active": True,
        "model_used": "gpt-4o-mini"
    }


# ============================================================================
# AUTH HEADER FIXTURES
# ============================================================================

@pytest.fixture
def headers_superadmin(login_tokens):
    return {"Authorization": f"Bearer {login_tokens.get('superadmin')}"}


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


# ============================================================================
# AUTHENTICATED CLIENT FIXTURES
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


# ============================================================================
# UTILITY FIXTURES FOR ENDPOINT TESTS
# ============================================================================

@pytest.fixture
def org_id_str():
    """Return test organization ID as a string (for endpoint tests)."""
    return str(ID_ORG_TEST)


# ============================================================================
# FACTORY FIXTURES (Auto-cleanup via doc_tracker)
# ============================================================================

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
# RATE-LIMITING TEST FIXTURE
# ============================================================================

@pytest.fixture
def enable_rate_limit_for_test():
    """Enable rate limiting for specific tests that need to verify rate-limit behavior.

    Toggles the limiter.enabled attribute directly, since slowapi's Limiter
    evaluates the `enabled` kwarg once at construction time - setting the
    DISABLE_RATE_LIMIT env var after import has no effect on an already-built
    Limiter instance.

    Usage:
        def test_rate_limited(self, client, enable_rate_limit_for_test):
            # Rate limiting will be active for this test
            ...
    """
    from app.api.endpoints.login import limiter
    original_value = limiter.enabled
    limiter.enabled = True
    yield
    limiter.enabled = original_value
