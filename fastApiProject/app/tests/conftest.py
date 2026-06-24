"""
Shared pytest fixtures and configuration for API tests.
Optimized for speed and reliable authentication in CI environments.
"""

import pytest
import os
import time
from datetime import datetime, timedelta, timezone
from starlette.testclient import TestClient
from bson import ObjectId
import sys
from typing import Dict, List

# Ensure tests use the host-mapped Mongo when running locally/CI where
# the service hostname `mongodb` may not be resolvable from the test runner.
os.environ.setdefault('MONGO_HOST', os.getenv('MONGO_HOST', '127.0.0.1'))

# Ensure tests default to dry-run mailer unless SES credentials are explicitly set
# (No Mailgun configuration in tests; prefer SES or dry-run behavior.)

# Ensure `fastApiProject` directory is on sys.path so tests can import
# the package as `fastApiProject` when pytest is run from the repository root.
HERE = os.path.abspath(os.path.dirname(__file__))
FASTAPI_PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
if FASTAPI_PROJECT not in sys.path:
    sys.path.insert(0, FASTAPI_PROJECT)

# Use absolute imports for compatibility
from fastApiProject.app.connector.connectorBDD import MongoAccess
from fastApiProject.app.core.security import hash_password
from fastApiProject.app.core.logger import get_logger

logger = get_logger(__name__)

# Constantes pour des tests cohérents
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ID_GROUPE_TEST = ObjectId()

# ============================================================================
# DOCUMENT TRACKER (CLEANUP)
# ============================================================================

class DocumentTracker:
    def __init__(self):
        self.tracked_docs: Dict[str, List[ObjectId]] = {}

    def track(self, collection_name: str, doc_id: ObjectId) -> None:
        if collection_name not in self.tracked_docs:
            self.tracked_docs[collection_name] = []
        if doc_id not in self.tracked_docs[collection_name]:
            self.tracked_docs[collection_name].append(doc_id)

    def cleanup(self, mongo_access: MongoAccess) -> None:
        for collection_name, doc_ids in self.tracked_docs.items():
            if not doc_ids:
                continue
            collection = getattr(mongo_access, f"{collection_name}_collection", None)
            if collection is not None:
                # Convert IDs intelligently: ObjectIds stay as-is, strings stay as strings
                # This handles both MongoDB ObjectIds and UUID strings
                cleaned_ids = []
                for doc_id in doc_ids:
                    if isinstance(doc_id, ObjectId):
                        cleaned_ids.append(doc_id)
                    elif isinstance(doc_id, str):
                        # Try to convert if it looks like hex (MongoDB ObjectId)
                        if len(doc_id) == 24 and all(c in '0123456789abcdefABCDEF' for c in doc_id):
                            try:
                                cleaned_ids.append(ObjectId(doc_id))
                            except Exception:
                                cleaned_ids.append(doc_id)  # Use string as-is if conversion fails
                        else:
                            cleaned_ids.append(doc_id)  # Use UUID or other string as-is
                    else:
                        cleaned_ids.append(doc_id)

                if cleaned_ids:
                    try:
                        collection.delete_many({"_id": {"$in": cleaned_ids}})
                    except Exception as e:
                        # Log but don't fail if cleanup has issues
                        import logging
                        logging.getLogger("conftest").warning(f"Failed to cleanup {collection_name}: {e}")

        self.tracked_docs.clear()

# ============================================================================
# SESSION-SCOPED FIXTURES (Run ONCE per test session)
# ============================================================================


def pytest_addoption(parser):
    parser.addoption(
        "--run-smoke-mail",
        action="store_true",
        default=False,
        help="Run smoke mail integration tests",
    )
    parser.addoption(
        "--run-smoke-mail-real",
        action="store_true",
        default=False,
        help="Allow real sends within smoke mail tests (use with --run-smoke-mail)",
    )


@pytest.fixture(scope="session")
def mongo_access_session():
    """Shared MongoDB access for session-level setup."""
    return MongoAccess()

def _initialize_mongodb_replica_set(mongo_client):
    """Initialize MongoDB as a single-node replica set for transaction support in tests."""
    import time

    try:
        # Check if replica set is already initialized
        repl_status = mongo_client.admin.command("replSetGetStatus")
        logger.info(f"✓ MongoDB replica set already initialized: {repl_status.get('set', 'unknown')}")
        return True
    except Exception as init_check_err:
        logger.debug(f"Replica set not yet initialized: {init_check_err}")
        pass  # Not initialized yet, proceed with initialization

    try:
        logger.info("→ Waiting for MongoDB to be ready...")
        import os
        host = os.getenv("MONGO_HOST", "mongodb")

        # Wait up to 30 seconds for MongoDB to be fully ready
        for attempt in range(30):
            try:
                mongo_client.admin.command("ping")
                logger.info(f"✓ MongoDB ping successful on attempt {attempt + 1}")
                break
            except Exception:
                if attempt < 29:
                    time.sleep(1)
                else:
                    raise

        logger.info(f"→ Initializing MongoDB single-node replica set...")

        initiate_config = {
            "_id": "rs0",
            "members": [
                {"_id": 0, "host": f"{host}:27017"}
            ]
        }
        logger.debug(f"  Config: {initiate_config}")

        mongo_client.admin.command("replSetInitiate", initiate_config)

        # Wait up to 20 seconds for replica set to be ready
        logger.info("→ Waiting for replica set to stabilize...")
        for attempt in range(20):
            time.sleep(1)
            try:
                repl_status = mongo_client.admin.command("replSetGetStatus")
                if repl_status.get('ok') == 1.0:
                    primary_ready = any(
                        m.get('state') == 1 for m in repl_status.get('members', [])
                    )
                    if primary_ready:
                        logger.info(f"✓ MongoDB replica set ready after {attempt + 1}s")
                        return True
            except Exception as wait_err:
                logger.debug(f"  Waiting... attempt {attempt + 1}: {wait_err}")

        logger.warning("⚠ Replica set may not be fully ready, but proceeding anyway")
        return True
    except Exception as e:
        logger.error(f"✗ Failed to initialize replica set: {type(e).__name__}: {e}")
        logger.error("  Transactions will NOT work in tests!")
        return False

@pytest.fixture(scope="session", autouse=True)
def setup_test_users(mongo_access_session):
    """Creates the 4 test users once at the start of the session."""
    mongo = mongo_access_session

    # Initialize replica set for transaction support (MUST complete before tests)
    replica_set_ready = _initialize_mongodb_replica_set(mongo.client)
    if not replica_set_ready:
        logger.warning("⚠ REPLICA SET NOT READY - Transactions will be DISABLED in tests")
        # Mark globally that transactions are NOT available
        os.environ["DISABLE_TRANSACTIONS"] = "1"
    else:
        logger.info("✓ REPLICA SET READY - Transactions ENABLED")
        os.environ.pop("DISABLE_TRANSACTIONS", None)

    # Attempt DB operations, but if MongoDB is unreachable, skip setup so gated
    # integration tests can be collected without requiring DB.
    try:
        test_emails = [
            "test.superadmin@test.com",
            "test.admin@test.com",
            "test.formateur@test.com",
            "test.forme@test.com"
        ]

        original_org_doc = mongo.organismes_collection.find_one({"_id": ID_ORG_TEST})
        original_group_doc = mongo.group_collection.find_one({"_id": ID_GROUPE_TEST})
        original_users_by_email = {}
        for existing_user in mongo.users_collection.find({"email": {"$in": test_emails}}):
            original_users_by_email[existing_user["email"]] = existing_user

        # 1. Create test organism (Option C: ObjectId in DB, strings in API)
        result = mongo.organismes_collection.replace_one({"_id": ID_ORG_TEST}, {
            "_id": ID_ORG_TEST,
            "nom": "Test Organization",
            "adresse": "1 Test Street",
            "ville": "Test City",
            "code_postal": "00000",
            "contact": "test@test.org",
            "created_at": datetime.utcnow()
        }, upsert=True)
        logger.info(f"✓ Created test organization: {ID_ORG_TEST} (matched={result.matched_count}, modified={result.modified_count}, upserted_id={result.upserted_id})")
        print(f"✓ SETUP: Created test organization: {ID_ORG_TEST}", file=sys.stderr)

        # Keep deterministic group reference available for test users.
        mongo.group_collection.update_one(
            {"_id": ID_GROUPE_TEST},
            {"$setOnInsert": {
                "_id": ID_GROUPE_TEST,
                "name": "test-group",
                "organism_id": ID_ORG_TEST,
                "created_at": datetime.utcnow(),
            }},
            upsert=True,
        )

        # 2. Create test users
        test_users = [
            {"email": "test.superadmin@test.com", "roles": ["SuperAdmin"], "organization_id": None},
            {"email": "test.admin@test.com", "roles": ["Admin"], "organization_id": ID_ORG_TEST},
            {"email": "test.formateur@test.com", "roles": ["Formateur"], "group_id": ID_GROUPE_TEST, "organization_id": ID_ORG_TEST},
            {"email": "test.forme@test.com", "roles": ["Formé"], "group_id": ID_GROUPE_TEST, "organization_id": ID_ORG_TEST},
        ]

        created_users = {}
        for user in test_users:
            user_data = {
                "email": user["email"],
                "hashed_password": hash_password("testtest"),
                "is_active": True,
                "is_configured": True,
                "roles": user["roles"],
                # Store organism_id as ObjectId (None for SuperAdmin, ID_ORG_TEST for others)
                "organism_id": user.get("organization_id"),
                "created_at": datetime.utcnow()
            }
            if "group_id" in user:
                user_data["group_id"] = user["group_id"]

            mongo.users_collection.replace_one(
                {"email": user["email"]},
                user_data,
                upsert=True,
            )
            db_user = mongo.users_collection.find_one({"email": user["email"]})
            created_users[user["roles"][0].lower()] = db_user

        yield created_users

        if original_org_doc:
            restore_org = dict(original_org_doc)
            restore_org.pop("_id", None)
            mongo.organismes_collection.update_one(
                {"_id": ID_ORG_TEST},
                {"$set": restore_org},
                upsert=True,
            )
        else:
            mongo.organismes_collection.delete_one({"_id": ID_ORG_TEST})

        for email in test_emails:
            original_user = original_users_by_email.get(email)
            if original_user:
                restore_user = dict(original_user)
                restore_user.pop("_id", None)
                mongo.users_collection.update_one(
                    {"email": email},
                    {"$set": restore_user},
                    upsert=True,
                )
            else:
                mongo.users_collection.delete_one({"email": email})

        if original_group_doc:
            restore_group = dict(original_group_doc)
            restore_group.pop("_id", None)
            mongo.group_collection.update_one(
                {"_id": ID_GROUPE_TEST},
                {"$set": restore_group},
                upsert=True,
            )
        else:
            mongo.group_collection.delete_one({"_id": ID_GROUPE_TEST})
    except Exception as e:
        # Log and continue — some test runs (smoke only) may not have Mongo available
        logger.warning(f"Skipping DB test setup: {e}")
        yield {}

@pytest.fixture(scope="session", autouse=True)
def setup_test_models(mongo_access_session):
    """Seeds test models into models_config_collection once at session start."""
    try:
        mongo = mongo_access_session

        # Seed test models matching model_config.json
        test_models = [
            {
                "model_id": "gpt-4o-mini",
                "model_path": "gpt-4o-mini",
                "provider": "openai",
                "type": "text",
                "display_name": "GPT-4o Mini",
                "description": "OpenAI's efficient text model for fast responses",
                "endpoint": "https://api.edenai.run/v2/text/generation/",
                "is_active": True,
                "created_at": datetime.utcnow()
            },
            {
                "model_id": "mistral-small",
                "model_path": "mistral-small",
                "provider": "google",
                "type": "text",
                "display_name": "Mistral Small",
                "description": "Google's fast multimodal model",
                "endpoint": "https://api.edenai.run/v2/text/generation/",
                "is_active": True,
                "created_at": datetime.utcnow()
            },
            {
                "model_id": "mistral-small",
                "model_path": "small",
                "provider": "mistral",
                "type": "text",
                "display_name": "Mistral Small",
                "description": "Mistral's compact and efficient text model",
                "endpoint": "https://api.edenai.run/v2/text/generation/",
                "is_active": True,
                "created_at": datetime.utcnow()
            },
            {
                "model_id": "dall-e-3",
                "model_path": "dall-e-3",
                "provider": "openai",
                "type": "image",
                "display_name": "DALL-E 3",
                "description": "OpenAI's image generation model",
                "endpoint": "https://api.edenai.run/v2/image/generation/",
                "is_active": True,
                "created_at": datetime.utcnow()
            },
            {
                "model_id": "amazon-nova-reel-1-0",
                "model_path": "amazon.nova-reel-v1:0",
                "provider": "amazon",
                "type": "video",
                "display_name": "Amazon Nova Reel 1.0",
                "description": "Amazon's video generation model",
                "endpoint": "https://api.edenai.run/v2/video/generation_async/",
                "is_active": True,
                "created_at": datetime.utcnow()
            }
        ]

        model_ids = [model["model_id"] for model in test_models]
        original_models_by_id = {}
        for existing_model in mongo.models_config_collection.find({"model_id": {"$in": model_ids}}):
            original_models_by_id[existing_model["model_id"]] = existing_model

        for model in test_models:
            mongo.models_config_collection.update_one(
                {"model_id": model["model_id"]},
                {"$set": model},
                upsert=True
            )

        yield test_models

        # Restore original docs if they existed before tests; otherwise remove test-only inserts.
        for model in test_models:
            model_id = model["model_id"]
            original_model = original_models_by_id.get(model_id)
            if original_model:
                restore_doc = dict(original_model)
                restore_doc.pop("_id", None)
                mongo.models_config_collection.update_one(
                    {"model_id": model_id},
                    {"$set": restore_doc},
                    upsert=True,
                )
            else:
                mongo.models_config_collection.delete_one({"model_id": model_id})
    except Exception as e:
        logger.warning(f"Skipping test models setup: {e}")
        yield []

@pytest.fixture(scope="session", autouse=True)
def setup_test_org_preferences(mongo_access_session, setup_test_users):
    """Creates default preferences for the test organization with all models."""
    import sys
    mongo = mongo_access_session

    print("\n" + "="*80, file=sys.stderr)
    print("🔧 FIXTURE: setup_test_org_preferences STARTING", file=sys.stderr)
    print("="*80, file=sys.stderr)

    # Define test models - these match what setup_test_models creates
    TEST_MODELS = [
        {"model_id": "gpt-4o-mini", "name": "GPT-4o Mini", "is_active": True},
        {"model_id": "gemini-2.0-flash", "name": "Gemini 2.0 Flash", "is_active": True},
        {"model_id": "mistral-small", "name": "Mistral Small", "is_active": True},
        {"model_id": "dall-e-3", "name": "DALL-E 3", "is_active": True},
        {"model_id": "amazon-nova-reel-1-0", "name": "Amazon Nova Reel 1.0", "is_active": True},
    ]
    test_model_ids = [m["model_id"] for m in TEST_MODELS]

    try:
        # Ensure test models exist in models_config_collection
        for model in TEST_MODELS:
            mongo.models_config_collection.update_one(
                {"model_id": model["model_id"]},
                {"$set": model},
                upsert=True
            )
        print(f"✓ Seeded {len(TEST_MODELS)} test models to MongoDB", file=sys.stderr)
        logger.info(f"Seeded {len(TEST_MODELS)} test models")
    except Exception as e:
        print(f"✗ Failed to seed test models: {e}", file=sys.stderr)
        logger.warning(f"Failed to seed test models: {e}")

    try:
        # Get all active models (either from setup_test_models or from our seed above)
        active_models = list(mongo.models_config_collection.find({"is_active": True}))
        allowed_model_ids = [model["model_id"] for model in active_models if model.get("model_id")]
        print(f"✓ Found {len(allowed_model_ids)} active models: {allowed_model_ids}", file=sys.stderr)
        logger.info(f"Found {len(allowed_model_ids)} active models in DB: {allowed_model_ids}")

        # If query fails or returns nothing, use our test model IDs as fallback
        if not allowed_model_ids:
            print(f"⚠ No active models in DB, using fallback test_model_ids", file=sys.stderr)
            logger.warning("No active models found in DB, using test model IDs as fallback")
            allowed_model_ids = test_model_ids
    except Exception as e:
        print(f"✗ Failed to query models: {e}", file=sys.stderr)
        logger.warning(f"Failed to query models, using fallback: {e}")
        allowed_model_ids = test_model_ids

    original_prefs = None
    try:
        # Check if preferences already exist for the test org
        original_prefs = mongo.preference_collection.find_one({"organism_id": ID_ORG_TEST})

        # Create/update preferences with all active models allowed
        mongo.preference_collection.update_one(
            {"organism_id": ID_ORG_TEST},
            {
                "$set": {
                    "organism_id": ID_ORG_TEST,
                    "allowed_models": allowed_model_ids,
                    "created_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow()
                }
            },
            upsert=True
        )
        print(f"✓ Created preferences for org {ID_ORG_TEST} with models: {allowed_model_ids}", file=sys.stderr)
        logger.info(f"Created preferences for org {ID_ORG_TEST} with models: {allowed_model_ids}")
    except Exception as e:
        print(f"✗ Failed to setup preferences: {e}", file=sys.stderr)
        logger.error(f"Failed to setup preferences: {e}")
        # Ensure we have models even if creation fails
        logger.warning(f"Using fallback models directly: {allowed_model_ids}")

    print("✓ FIXTURE: setup_test_org_preferences COMPLETE", file=sys.stderr)
    print("="*80 + "\n", file=sys.stderr)

    # Always yield, even if preferences setup failed
    yield

    # Cleanup: Restore original preferences if they existed, otherwise remove test preferences
    try:
        if original_prefs:
            restore_prefs = dict(original_prefs)
            restore_prefs.pop("_id", None)
            mongo.preference_collection.update_one(
                {"organism_id": ID_ORG_TEST},
                {"$set": restore_prefs},
                upsert=True,
            )
        else:
            mongo.preference_collection.delete_one({"organism_id": ID_ORG_TEST})
    except Exception as e:
        logger.error(f"Failed to cleanup preferences: {e}")

@pytest.fixture
def client():
    # Import `app` lazily to avoid initializing the full application (and
    # MongoDB connections) during pytest collection for gated/integration tests
    # that may be skipped by environment flags.
    from fastApiProject.main import app
    return TestClient(app)


# Autouse fixture to monkeypatch MailService.send_invite to a no-op during tests.
# This prevents DryRunMailer from writing files and avoids external network calls.
@pytest.fixture(autouse=True)
def _mock_mail_send(monkeypatch, request):
    """Autouse fixture to mock MailService.send_invite in most tests.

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

@pytest.fixture(scope="session", autouse=True)
def setup_edenai_mock_env():
    """Set a fake EdenAI API key to prevent real HTTP calls to edenai.com."""
    original_key = os.environ.get("EDENAI_API_KEY")
    os.environ["EDENAI_API_KEY"] = "test-key-fake-not-real-prevents-real-calls"  # pragma: allowlist secret
    yield
    if original_key is not None:
        os.environ["EDENAI_API_KEY"] = original_key
    else:
        os.environ.pop("EDENAI_API_KEY", None)

@pytest.fixture
def mock_edenai(monkeypatch):
    """Mock EdenAI to prevent real API calls and credit usage.

    Usage: Add 'mock_edenai' as a fixture parameter to any test that needs it.
    """
    from unittest.mock import AsyncMock, MagicMock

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

@pytest.fixture(scope="session")
def login_tokens(setup_test_users):
    """Logs in all test users once. Uses a throwaway client to avoid polluting the shared client with auth cookies."""
    tokens = {}
    if not setup_test_users:
        return tokens

    from fastApiProject.main import app
    with TestClient(app) as login_client:
        for role_key, user in setup_test_users.items():
            key = "student" if role_key == "formé" else role_key
            response = login_client.post(
                "/auth/token",
                data={"username": user["email"], "password": "testtest"}
            )
            if response.status_code == 200:
                tokens[key] = response.json()["access_token"]
    return tokens

@pytest.fixture
def superadmin_credentials():
    """Provides default superadmin credentials."""
    return {
        "email": "test.superadmin@test.com",
        "password": "testtest"
    }

@pytest.fixture
def formateur_credentials():
    """Provides default formateur credentials."""
    return {
        "email": "test.formateur@test.com",
        "password": "testtest"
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


# Test email fixture for integration tests that send real emails.
@pytest.fixture(scope="session")
def test_email():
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
# FUNCTION-SCOPED FIXTURES (Run for EACH test)
# ============================================================================

@pytest.fixture(scope="function")
def mongo_access():
    return MongoAccess()

@pytest.fixture(scope="function")
def doc_tracker():
    return DocumentTracker()

@pytest.fixture(autouse=True)
def cleanup_after_test(mongo_access, doc_tracker):
    yield
    doc_tracker.cleanup(mongo_access)

# ============================================================================
# HELPER FIXTURES
# ============================================================================
@pytest.fixture
def headers_superadmin(login_tokens):
    return {"Authorization": f"Bearer {login_tokens.get('superadmin')}"}

@pytest.fixture
def sample_prompt_data():
    return {
        "user_prompt": "What is machine learning?",
        "answer": "Machine learning is...",
        "is_active": True,
        "model_used": "gpt-4o-mini"
    }

# ============================================================================
# PREFERENCES FIXTURES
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
def student_headers(login_tokens):
    token = login_tokens.get("student")
    if token:
        return {
            "Authorization": f"Bearer {token}",
            "X-Organism-ID": str(ID_ORG_TEST)
        }
    return {}


# ============================================================================
# PHASE 3 ENDPOINT TEST FIXTURES (8 CRITICAL FIXTURES)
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
def org_id_str():
    """Return test organization ID as a string (for endpoint tests)."""
    return str(ID_ORG_TEST)


@pytest.fixture
def valid_but_missing_objectid():
    """Return a valid ObjectId that doesn't exist in the database."""
    return str(ObjectId())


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
