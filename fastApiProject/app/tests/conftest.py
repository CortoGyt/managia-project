"""
Shared pytest fixtures and configuration for API tests.
Optimized for speed and reliable authentication in CI environments.
"""

# ============================================================================
# CRITICAL: Set APP_ENV=test BEFORE any imports
# ============================================================================
# This must run BEFORE importing config.py, so that config.py's module-level
# _load_layered_env() will correctly load .env.test instead of base .env
import os
from typing import ClassVar

os.environ["APP_ENV"] = "test"
os.environ["DISABLE_RATE_LIMIT"] = "1"  # Disable rate-limiting in tests by default

import sys
import time
from datetime import datetime, timezone

import pytest
from bson import ObjectId
from starlette.testclient import TestClient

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
from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.core.security import hash_password

logger = get_logger(__name__)

# Constantes pour des tests cohérents
ID_ORG_TEST = ObjectId('69c2ab6efc63cb82d941e919')
ID_GROUPE_TEST = ObjectId()

# ============================================================================
# DOCUMENT TRACKER (CLEANUP)
# ============================================================================

class DocumentTracker:
    # Valid MongoAccess collection names (without _collection suffix or _db suffix)
    VALID_COLLECTIONS: ClassVar[set[str]] = {
        "users",
        "sessions",
        "prompt",
        "video",
        "image",
        "documentation",
        "organismes",
        "models_config",
        "preference",
        "commentaire",
        "facture",
        "group",
        "session_templates",
    }

    def __init__(self):
        self.tracked_docs: dict[str, list[ObjectId]] = {}

    def track(self, collection_name: str, doc_id: ObjectId) -> None:
        """
        Track a document for cleanup. Validates collection name against known MongoAccess properties.

        Raises ValueError immediately if collection_name doesn't match MongoAccess properties,
        turning this class of bug into an instant test failure.
        """
        # VALIDATION: Check collection name against known set
        if collection_name not in self.VALID_COLLECTIONS:
            invalid_msg = (
                f"[ERROR] INVALID COLLECTION NAME IN TRACKING: '{collection_name}'\n"
                f"   Valid collections: {sorted(self.VALID_COLLECTIONS)}\n"
                f"   This is likely a bug: collection names should match MongoAccess properties without '_db' suffix.\n"
                f"   Examples: track('users', id) NOT track('users_db', id)\n"
                f"             track('organismes', id) NOT track('organismes_db', id)"
            )
            raise ValueError(invalid_msg)

        if collection_name not in self.tracked_docs:
            self.tracked_docs[collection_name] = []
        if doc_id not in self.tracked_docs[collection_name]:
            self.tracked_docs[collection_name].append(doc_id)

    def cleanup(self, mongo_access: MongoAccess) -> None:
        import logging
        log = logging.getLogger("conftest")
        log.info(f"=== CLEANUP START === tracked_docs={self.tracked_docs}")

        for collection_name, doc_ids in self.tracked_docs.items():
            if not doc_ids:
                log.info(f"  Skipping {collection_name}: no docs to clean")
                continue

            collection = getattr(mongo_access, f"{collection_name}_collection", None)
            attr_name = f"{collection_name}_collection"
            log.info(f"  Looking for attribute: {attr_name}")
            log.info(f"  Got collection: {collection is not None} (type: {type(collection).__name__ if collection is not None else 'None'})")

            if collection is not None:  # PyMongo Collections don't support bool()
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
                                converted = ObjectId(doc_id)
                                cleaned_ids.append(converted)
                                log.info(f"    Converted string '{doc_id}' to ObjectId: {converted}")
                            except Exception as e:  # noqa: BLE001
                                log.warning(f"    Failed to convert '{doc_id}': {e}, using as string")
                                cleaned_ids.append(doc_id)
                        else:
                            log.info(f"    String '{doc_id}' doesn't look like ObjectId hex, keeping as string")
                            cleaned_ids.append(doc_id)
                    else:
                        log.info(f"    Unknown type {type(doc_id).__name__}: {doc_id}")
                        cleaned_ids.append(doc_id)

                log.info(f"  Final cleaned_ids for {collection_name}: {len(cleaned_ids)} IDs (types: {[type(x).__name__ for x in cleaned_ids]})")

                if cleaned_ids:
                    try:
                        query = {"_id": {"$in": cleaned_ids}}
                        log.info(f"  Executing delete_many with {len(cleaned_ids)} IDs")
                        result = collection.delete_many(query)
                        log.info(f"  Delete result: deleted_count={result.deleted_count}")

                        # VERIFY the delete actually worked
                        remaining = collection.count_documents(query)
                        log.info(f"  Verification: {remaining} documents still match the query")
                        if remaining > 0:
                            log.error(f"   WARNING: Delete reported success but {remaining} docs still exist!")
                    except Exception as e:
                        log.warning(f"  Failed to cleanup {collection_name}: {e}", exc_info=True)
            else:
                log.warning(f"  Collection property '{attr_name}' not found on {type(mongo_access).__name__}")

        self.tracked_docs.clear()
        log.info("=== CLEANUP END === tracked_docs cleared")

        self.tracked_docs.clear()

def track_users_by_email(mongo_access: MongoAccess, doc_tracker: DocumentTracker, emails: list) -> None:
    """
    Helper function to track users by email for cleanup.
    Use this after API endpoints create users (e.g., CSV import, user management).

    Example:
        track_users_by_email(mongo_access, doc_tracker, ["alice@test.com", "bob@test.com"])
    """
    for email in emails:
        user_doc = mongo_access.users_collection.find_one({"email": email})
        if user_doc and user_doc.get("_id"):
            doc_tracker.track("users", user_doc["_id"])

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

    try:
        # Check if replica set is already initialized
        repl_status = mongo_client.admin.command("replSetGetStatus")
        logger.info(f"[OK] MongoDB replica set already initialized: {repl_status.get('set', 'unknown')}")
        return True
    except Exception as init_check_err:  # noqa: BLE001
        logger.debug(f"Replica set not yet initialized: {init_check_err}")
        # Not initialized yet, proceed with initialization

    try:
        logger.info("→ Waiting for MongoDB to be ready...")
        import os
        host = os.getenv("MONGO_HOST", "mongodb")

        # Wait up to 30 seconds for MongoDB to be fully ready
        for attempt in range(30):
            try:
                mongo_client.admin.command("ping")
                logger.info(f"[OK] MongoDB ping successful on attempt {attempt + 1}")
                break
            except Exception:
                if attempt < 29:
                    time.sleep(1)
                else:
                    raise

        logger.info("→ Initializing MongoDB single-node replica set...")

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
                        logger.info(f"[OK] MongoDB replica set ready after {attempt + 1}s")
                        return True
            except Exception as wait_err:  # noqa: BLE001
                logger.debug(f"  Waiting... attempt {attempt + 1}: {wait_err}")

        logger.warning("[WARNING] Replica set may not be fully ready, but proceeding anyway")
        return True
    except Exception as e:  # noqa: BLE001
        logger.error(f"[FAIL] Failed to initialize replica set: {type(e).__name__}: {e}")
        logger.error("  Transactions will NOT work in tests!")
        return False

@pytest.fixture(scope="session")
def wipe_test_database(mongo_access_session):
    """
    Session-scoped fixture that wipes the test database at the start of each test session.

    Runs ONCE before any tests (when depended on by another fixture).
    SAFETY: Hard assertion that target database name ends in '_test' prevents accidental
    wipe of production databases (managia, testdb, etc.).

    Workflow:
    1. Initialize replica set for transaction support
    2. Assert target database is a test-only database (_test suffix)
    3. Drop entire database to guarantee clean slate
    4. Log clearly what was done
    """
    mongo = mongo_access_session

    # Step 1: Ensure replica set is ready
    logger.info("→ Initializing replica set for test database isolation...")
    replica_set_ready = _initialize_mongodb_replica_set(mongo.client)
    if not replica_set_ready:
        logger.warning("[WARNING] Replica set initialization incomplete; proceeding anyway")
    else:
        logger.info("[OK] MongoDB replica set ready")

    # Step 2: Get the configured database name from environment
    db_name = os.getenv("MONGO_DB", "unknown").strip()

    # CRITICAL SAFETY CHECK: Refuse to wipe if database name doesn't indicate it's a test DB
    if not db_name.endswith("_test"):
        error_msg = (
            f"SAFETY VIOLATION: Cannot wipe database '{db_name}'   "
            f"only databases ending in '_test' are allowed. "
            f"This prevents accidental deletion of production data. "
            f"Current MONGO_DB env var: {os.getenv('MONGO_DB', 'NOT SET')}. "
            f"Expected: managia_test or similar _test suffix."
        )
        logger.error(f"[FAIL] {error_msg}")
        raise ValueError(error_msg)

    # Step 3: Explicit verification before wipe   Log the exact database name
    logger.info(f"[OK] DATABASE WIPE VERIFICATION: Target db_name = '{db_name}' (ends with '_test'? {db_name.endswith('_test')})")
    # DO NOT PROCEED PAST THIS POINT UNTIL USER CONFIRMS THE LOGGED db_name VALUE

    # Step 4: Drop the test database to guarantee clean slate
    try:
        logger.info(f"→ Wiping database '{db_name}' (test isolation)...")
        mongo.client.drop_database(db_name)
        logger.info(f"[OK] Wiped '{db_name}' for clean test run   all collections dropped")
    except Exception as e:
        logger.error(f"[FAIL] Failed to wipe database '{db_name}': {type(e).__name__}: {e}")
        raise

@pytest.fixture(scope="session", autouse=True)
def setup_test_users(mongo_access_session, wipe_test_database):
    """Creates the 4 test users once at the start of the session."""
    mongo = mongo_access_session

    # Initialize replica set for transaction support (MUST complete before tests)
    replica_set_ready = _initialize_mongodb_replica_set(mongo.client)
    if not replica_set_ready:
        logger.warning("[WARNING] REPLICA SET NOT READY - Transactions will be DISABLED in tests")
        # Mark globally that transactions are NOT available
        os.environ["DISABLE_TRANSACTIONS"] = "1"
    else:
        logger.info("[OK] REPLICA SET READY - Transactions ENABLED")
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

        # 1. Create test organism (Option C: ObjectId in DB, strings in API)
        result = mongo.organismes_collection.replace_one({"_id": ID_ORG_TEST}, {
            "_id": ID_ORG_TEST,
            "nom": "Test Organization",
            "adresse": "1 Test Street",
            "ville": "Test City",
            "code_postal": "00000",
            "contact": "test@test.org",
            "org_code": "TESTORG",
            "created_at": datetime.now(timezone.utc)
        }, upsert=True)
        logger.info(f"[OK] Created test organization: {ID_ORG_TEST} (matched={result.matched_count}, modified={result.modified_count}, upserted_id={result.upserted_id})")
        print(f"[OK] SETUP: Created test organization: {ID_ORG_TEST}", file=sys.stderr)

        # Keep deterministic group reference available for test users.
        mongo.group_collection.update_one(
            {"_id": ID_GROUPE_TEST},
            {"$setOnInsert": {
                "_id": ID_GROUPE_TEST,
                "name": "test-group",
                "organism_id": ID_ORG_TEST,
                "created_at": datetime.now(timezone.utc),
            }},
            upsert=True,
        )

        # 2. Create test users
        test_users = [
            {"email": "test.superadmin@test.com", "roles": ["SuperAdmin"], "organization_id": None, "matricule": "TEST-SA-001"},
            {"email": "test.admin@test.com", "roles": ["Admin"], "organization_id": ID_ORG_TEST, "matricule": "TEST-AD-001"},
            {"email": "test.formateur@test.com", "roles": ["Formateur"], "group_id": ID_GROUPE_TEST, "organization_id": ID_ORG_TEST, "matricule": "TEST-FO-001"},
            {"email": "test.forme@test.com", "roles": ["Formé"], "group_id": ID_GROUPE_TEST, "organization_id": ID_ORG_TEST, "matricule": "TEST-FM-001"},
        ]

        created_users = {}
        for user in test_users:
            user_data = {
                "email": user["email"],
                "hashed_password": hash_password("testtest"),
                "is_active": True,
                "is_configured": True,
                "nom": "Test",
                "prenom": user["roles"][0],  # Use role as prenom for easy identification
                "roles": user["roles"],
                # Store organism_id as ObjectId (None for SuperAdmin, ID_ORG_TEST for others)
                "organism_id": user.get("organization_id"),
                "matricule": user.get("matricule"),  # Distinct per role from test_users
                "created_at": datetime.now(timezone.utc)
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

        # Cleanup: Delete exactly what we created (unconditional, no snapshot comparison)
        try:
            mongo.organismes_collection.delete_one({"_id": ID_ORG_TEST})
            for email in test_emails:
                mongo.users_collection.delete_one({"email": email})
            mongo.group_collection.delete_one({"_id": ID_GROUPE_TEST})
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to cleanup test fixtures (users/org/group): {e}")
    except Exception as e:  # noqa: BLE001
        # Log and continue - some test runs (smoke only) may not have Mongo available
        logger.warning(f"Skipping DB test setup: {e}")
        yield {}

@pytest.fixture(scope="session")
def setup_test_models(wipe_test_database, mongo_access_session):
    """Seeds test models into models_config_collection once at session start.

    Depends on wipe_test_database to ensure the database is wiped first, then seeds complete models.
    """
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
                "created_at": datetime.now(timezone.utc)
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
                "created_at": datetime.now(timezone.utc)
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
                "created_at": datetime.now(timezone.utc)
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
                "created_at": datetime.now(timezone.utc)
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
                "created_at": datetime.now(timezone.utc)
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

        # Verify models were inserted
        inserted_count = mongo.models_config_collection.count_documents({"model_id": {"$in": model_ids}})
        print(f"[OK] setup_test_models seeded {inserted_count} models to DB", file=sys.stderr)
        logger.info(f"setup_test_models: Seeded {inserted_count} models")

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
        print(f"[FAIL] setup_test_models FAILED: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        logger.error(f"setup_test_models failed: {e}")
        raise

@pytest.fixture(scope="session", autouse=True)
def setup_test_org_preferences(mongo_access_session, setup_test_users, setup_test_models):
    """Creates default preferences for the test organization with all models.

    Depends on setup_test_models to ensure complete model documents (with type field)
    are seeded before this fixture runs.
    """
    import sys
    mongo = mongo_access_session

    print("\n" + "="*80, file=sys.stderr)
    print("[FIXTURE] setup_test_org_preferences STARTING", file=sys.stderr)
    print("="*80, file=sys.stderr)

    try:
        # Get all active models (setup_test_models already seeded them)
        # NOTE: setup_test_models is now a dependency, so complete models with 'type' field exist
        active_models = list(mongo.models_config_collection.find({"is_active": True}))
        allowed_model_ids = [model["model_id"] for model in active_models if model.get("model_id")]
        print(f"[OK] Found {len(allowed_model_ids)} active models: {allowed_model_ids}", file=sys.stderr)
        logger.info(f"Found {len(allowed_model_ids)} active models in DB: {allowed_model_ids}")

        # If query fails or returns nothing, this is an error - we should NOT have incomplete models
        if not allowed_model_ids:
            print("[FAIL] ERROR: No active models in DB after setup_test_models! Models were not seeded.", file=sys.stderr)
            logger.error("No active models found in DB after setup_test_models dependency ran")
            raise RuntimeError("setup_test_models failed to seed models")
    except Exception as e:
        print(f"[FAIL] Failed to query models: {e}", file=sys.stderr)
        logger.error(f"Failed to query models: {e}")
        raise

    try:
        # Create/update preferences with all active models allowed
        mongo.preference_collection.update_one(
            {"organism_id": ID_ORG_TEST},
            {
                "$set": {
                    "organism_id": ID_ORG_TEST,
                    "allowed_models": allowed_model_ids,
                    "created_at": datetime.now(timezone.utc),
                    "updated_at": datetime.now(timezone.utc)
                }
            },
            upsert=True
        )
        print(f"[OK] Created preferences for org {ID_ORG_TEST} with models: {allowed_model_ids}", file=sys.stderr)
        logger.info(f"Created preferences for org {ID_ORG_TEST} with models: {allowed_model_ids}")
    except Exception as e:  # noqa: BLE001
        print(f"[FAIL] Failed to setup preferences: {e}", file=sys.stderr)
        logger.error(f"Failed to setup preferences: {e}")
        # Ensure we have models even if creation fails
        logger.warning(f"Using fallback models directly: {allowed_model_ids}")

    print("[OK] FIXTURE: setup_test_org_preferences COMPLETE", file=sys.stderr)
    print("="*80 + "\n", file=sys.stderr)

    # Always yield, even if preferences setup failed
    yield

    # Cleanup: Delete exactly what we created (unconditional, no snapshot comparison)
    try:
        mongo.preference_collection.delete_one({"organism_id": ID_ORG_TEST})
    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to cleanup preferences: {e}")

    try:
        for model_id in allowed_model_ids:
            mongo.models_config_collection.delete_one({"model_id": model_id})
    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to cleanup models_config: {e}")

@pytest.fixture
def client():
    # Import `app` lazily to avoid initializing the full application (and
    # MongoDB connections) during pytest collection for gated/integration tests
    # that may be skipped by environment flags.
    from fastApiProject.main import app
    return TestClient(app)


# Autouse fixture to monkeypatch MailService.send_invite to a no-op during tests.
# This prevents DryRunMailer from writing files and avoids external network calls.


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
            try:
                response = login_client.post(
                    "/auth/token",
                    data={"username": user["email"], "password": "testtest"}
                )
                if response.status_code == 200:
                    tokens[key] = response.json()["access_token"]
                else:
                    logger.warning(f"Failed to login {key} user ({user['email']}): status={response.status_code}")
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Error logging in {key} user: {e}")

        # Ensure formateur token is present (needed for test_preferences_endpoints.py tests)
        # MOVED INSIDE the `with` block to fix scope bug
        if "formateur" not in tokens and setup_test_users.get("formateur"):
            logger.warning("Formateur token missing - retrying login for formateur")
            try:
                user = setup_test_users["formateur"]
                response = login_client.post(
                    "/auth/token",
                    data={"username": user["email"], "password": "testtest"}
                )
                if response.status_code == 200:
                    tokens["formateur"] = response.json()["access_token"]
                    logger.info("Successfully created formateur token on retry")
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Failed to create formateur token even on retry: {e}")

    return tokens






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
def org_id_str():
    """Return test organization ID as a string."""
    return str(ID_ORG_TEST)


@pytest.fixture
def valid_but_missing_objectid():
    """Return a valid ObjectId that doesn't exist in the database."""
    return str(ObjectId())


# ============================================================================
# CSV TEST DATA FIXTURES (shared across all test types)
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
# PREFERENCES FIXTURES (shared across all test types)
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
def headers_superadmin(login_tokens):
    return {"Authorization": f"Bearer {login_tokens.get('superadmin')}"}
