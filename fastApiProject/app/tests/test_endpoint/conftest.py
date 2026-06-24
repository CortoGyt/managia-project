"""
Pytest fixtures for endpoint tests.
Provides request/response fixtures, authenticated clients, factories, and CSV test data.
"""

import pytest
import os
from datetime import datetime, timezone
from bson import ObjectId
from starlette.testclient import TestClient
from fastApiProject.app.core.security import hash_password
from fastApiProject.app.core.logger import get_logger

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
    """Provides sample data for comment tests (French field names kept — API contract)."""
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


@pytest.fixture
def valid_but_missing_objectid():
    """Return a valid ObjectId that doesn't exist in the database."""
    return str(ObjectId())


# ============================================================================
# FACTORY FIXTURES (Auto-cleanup via doc_tracker)
# ============================================================================

@pytest.fixture
def db_user_factory(mongo_access, doc_tracker):
    """Factory to create test users in MongoDB, auto-cleaned up after test."""
    def _create_user(email=None, roles=None, password="TestPassword123!", **kwargs):  # pragma: allowlist secret
        email = email or f"testuser.{ObjectId()}@test.com"
        roles = roles or ["Formé"]

        user_data = {
            "email": email,
            "hashed_password": hash_password(password),
            "is_active": True,
            "is_configured": True,
            "roles": roles,
            "organization_id": ID_ORG_TEST,
            "created_at": datetime.utcnow(),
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
# CSV TEST DATA FIXTURES
# ============================================================================

@pytest.fixture
def csv_valid():
    """Valid CSV content for user import with correct column names."""
    return """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
Python101,DUPONT,Jean,jean.dupont@test.com,MARTIN,Alice,alice.martin@test.com
Python101,DUPONT,Jean,jean.dupont@test.com,BERNARD,Bob,bob.bernard@test.com
Python102,SMITH,Marie,marie.smith@test.com,GARCIA,Carlos,carlos.garcia@test.com"""


@pytest.fixture
def csv_duplicates():
    """CSV with duplicate student emails (should fail validation)."""
    return """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
Python101,DUPONT,Jean,jean.dupont@test.com,MARTIN,Alice,alice.martin@test.com
Python101,SMITH,Marie,marie.smith@test.com,MARTIN,Alice,alice.martin@test.com
Python102,JOHNSON,Bob,bob.johnson@test.com,GARCIA,Carlos,carlos.garcia@test.com"""


@pytest.fixture
def csv_bad_organisme():
    """CSV with rows - note: organisme validation happens at confirm stage, not preview."""
    return """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail
BadOrg,DUPONT,Jean,jean.dupont@test.com,MARTIN,Alice,alice.martin@test.com
BadOrg,SMITH,Marie,marie.smith@test.com,BERNARD,Bob,bob.bernard@test.com"""


@pytest.fixture
def csv_missing_password_field():
    """CSV with missing required columns (simulates upload with wrong format)."""
    return """Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM
Python101,DUPONT,Jean,jean.dupont@test.com,MARTIN
Python101,SMITH,Marie,marie.smith@test.com,BERNARD"""


# ============================================================================
# PREFERENCES FIXTURES (use global constants from root)
# ============================================================================

@pytest.fixture
def test_org_id():
    """Generate a test organization ID as ObjectId (Option C)."""
    return ObjectId()


@pytest.fixture
def test_preference_doc(test_org_id):
    """Create a test preference document with organism_id as ObjectId (Option C)."""
    return {
        "organism_id": test_org_id,  # Store as ObjectId
        "allowed_models": ["mistral-small", "gpt-4o-mini"],
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
