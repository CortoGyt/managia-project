"""
Pytest configuration and shared fixtures for API tests.

This module provides:
- Test client setup
- Database fixtures
- User authentication fixtures
- Sample data factories
- Document tracking for safe cleanup
- Mock setup

⚠️ CRITICAL: Document Tracking
All test documents are tracked using DocumentTracker to prevent deleting existing data.
Tests can only delete documents they created - never full collections.
"""

import pytest
import os
import time
from datetime import datetime, timedelta
from starlette.testclient import TestClient
from bson import ObjectId
import sys
from typing import Dict, List, Tuple

# Add parent directory to path to import app modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from main import app
from app.connector.connectorBDD import MongoAccess
from app.core.security import hash_password


# ============================================================================
# DOCUMENT TRACKER - CRITICAL FOR DATABASE SAFETY
# ============================================================================

class DocumentTracker:
    """
    Tracks all documents created during a test to ensure safe cleanup.
    
    This prevents accidental deletion of existing production/test data by
    ensuring we only delete documents that were created during this specific test.
    
    CRITICAL RULE: Never use deleteMany({}) - only delete tracked documents by ID.
    """
    def __init__(self):
        self.tracked_docs: Dict[str, List[ObjectId]] = {}
    
    def track(self, collection_name: str, doc_id: ObjectId) -> None:
        """Track a document created during the test."""
        if collection_name not in self.tracked_docs:
            self.tracked_docs[collection_name] = []
        if doc_id not in self.tracked_docs[collection_name]:
            self.tracked_docs[collection_name].append(doc_id)
    
    def track_many(self, collection_name: str, doc_ids: List[ObjectId]) -> None:
        """Track multiple documents created during the test."""
        for doc_id in doc_ids:
            self.track(collection_name, doc_id)
    
    def cleanup(self, mongo_access: MongoAccess) -> None:
        """
        Delete ONLY the tracked documents. Never delete entire collections.
        This is the only safe way to clean up test data.
        """
        for collection_name, doc_ids in self.tracked_docs.items():
            if not doc_ids:
                continue
            
            # Get the collection using mongo_access
            collection = getattr(mongo_access, f"{collection_name}_collection", None)
            if collection is None:
                # Try alternative naming patterns
                collection = getattr(mongo_access, f"{collection_name}_db", None)
            
            if collection is None:
                print(f"⚠️  Warning: Collection '{collection_name}' not found. Skipping cleanup.")
                continue
            
            # Delete only the tracked documents by ID
            # Handle both ObjectId and string representations (for API responses)
            try:
                # Convert string IDs back to ObjectId if needed
                mongo_ids = []
                for doc_id in doc_ids:
                    if isinstance(doc_id, str):
                        try:
                            mongo_ids.append(ObjectId(doc_id))
                        except Exception:
                            # If it's not a valid ObjectId string, use as-is
                            mongo_ids.append(doc_id)
                    else:
                        mongo_ids.append(doc_id)
                
                result = collection.delete_many({"_id": {"$in": mongo_ids}})
                print(f"✓ Cleaned up {result.deleted_count} test documents from {collection_name}")
            except Exception as e:
                print(f"⚠️  Error cleaning up {collection_name}: {e}")


# Shared test organization ID for all test users
TEST_ORG_ID = ObjectId()
TEST_GROUP_ID = ObjectId()


@pytest.fixture(scope="session", autouse=True)
def setup_test_users():
    """
    Session-scoped fixture that creates all 4 test users ONCE at the start.
    
    This ensures all test users exist in the database before any tests run,
    so they're available for all tests to use.
    
    autouse=True means this fixture runs automatically without needing to be requested.
    """
    mongo = MongoAccess()
    
    test_users = [
        {
            "email": "test.superadmin@test.com",
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "roles": ["SuperAdmin"],
            "organism_id": TEST_ORG_ID,
            "created_at": datetime.utcnow()
        },
        {
            "email": "test.admin@test.com",
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "roles": ["Admin"],
            "organism_id": TEST_ORG_ID,
            "created_at": datetime.utcnow()
        },
        {
            "email": "test.formateur@test.com",
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "roles": ["Formateur"],
            "organism_id": TEST_ORG_ID,
            "group_id": TEST_GROUP_ID,
            "created_at": datetime.utcnow()
        },
        {
            "email": "test.forme@test.com",
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "roles": ["Formé"],
            "organism_id": TEST_ORG_ID,
            "group_id": TEST_GROUP_ID,
            "created_at": datetime.utcnow()
        }
    ]
    
    for user_data in test_users:
        mongo.users_collection.replace_one(
            {"email": user_data["email"]},
            user_data,
            upsert=True
        )


@pytest.fixture(scope="session")
def client():
    """Create a test client for the FastAPI app."""
    return TestClient(app)


@pytest.fixture(scope="function")
def mongo_access():
    """Get MongoDB access instance."""
    return MongoAccess()


@pytest.fixture(scope="function")
def db(mongo_access):
    """Get database instance."""
    return mongo_access.get_db_access()


@pytest.fixture(scope="function")
def doc_tracker():
    """
    Create a document tracker for this test.
    Use this to track any documents created during the test.
    
    Example:
        result = mongo_access.users_collection.insert_one(user_data)
        doc_tracker.track("users", result.inserted_id)
    """
    return DocumentTracker()


@pytest.fixture(autouse=True)
def cleanup_after_test(mongo_access, doc_tracker):
    """
    Clean up ONLY test data after each test.
    
    This fixture is automatically used by all tests.
    It cleans up only the documents that were tracked during the test,
    preserving all existing data.
    
    ✓ SAFE: Only deletes documents tracked with doc_tracker
    ✗ UNSAFE: Never uses deleteMany({}) or deletes entire collections
    """
    yield
    
    # Clean up tracking should happen after the test completes
    doc_tracker.cleanup(mongo_access)


# ============================================================================
# AUTHENTICATION FIXTURES
# ============================================================================

@pytest.fixture
def test_superadmin_user(mongo_access, doc_tracker):
    """Create a test superadmin user."""
    user_data = {
        "email": "test.superadmin@test.com",
        "hashed_password": hash_password("testtest"),
        "is_active": True,
        "is_configured": True,
        "roles": ["SuperAdmin"],
        "organism_id": TEST_ORG_ID,
        "created_at": datetime.utcnow()
    }
    # Use replace_one with upsert to handle existing test data
    result = mongo_access.users_collection.replace_one(
        {"email": "test.superadmin@test.com"},
        user_data,
        upsert=True
    )
    # Ensure _id is in user_data
    if result.upserted_id:
        user_data["_id"] = result.upserted_id
    else:
        # Get the existing document's ID if it was a replacement
        existing = mongo_access.users_collection.find_one({"email": "test.superadmin@test.com"})
        if existing:
            user_data["_id"] = existing["_id"]
    
    yield user_data


@pytest.fixture
def test_admin_user(mongo_access, doc_tracker):
    """Create a test admin user."""
    user_data = {
        "email": "test.admin@test.com",
        "hashed_password": hash_password("testtest"),
        "is_active": True,
        "is_configured": True,
        "roles": ["Admin"],
        "organism_id": TEST_ORG_ID,
        "created_at": datetime.utcnow()
    }
    # Use replace_one with upsert to handle existing test data
    result = mongo_access.users_collection.replace_one(
        {"email": "test.admin@test.com"},
        user_data,
        upsert=True
    )
    # Ensure _id is in user_data (do not track fixture users for cleanup)
    if result.upserted_id:
        user_data["_id"] = result.upserted_id
    else:
        # Get the existing document's ID if it was a replacement
        existing = mongo_access.users_collection.find_one({"email": "test.admin@test.com"})
        if existing:
            user_data["_id"] = existing["_id"]
    
    yield user_data


@pytest.fixture
def test_formateur_user(mongo_access, doc_tracker):
    """Create a test formateur (trainer) user."""
    user_data = {
        "email": "test.formateur@test.com",
        "hashed_password": hash_password("testtest"),
        "is_active": True,
        "is_configured": True,
        "roles": ["Formateur"],
        "organism_id": TEST_ORG_ID,
        "group_id": TEST_GROUP_ID,
        "created_at": datetime.utcnow()
    }
    # Use replace_one with upsert to handle existing test data
    result = mongo_access.users_collection.replace_one(
        {"email": "test.formateur@test.com"},
        user_data,
        upsert=True
    )
    # Ensure _id is in user_data (do not track fixture users for cleanup)
    if result.upserted_id:
        user_data["_id"] = result.upserted_id
    else:
        # Get the existing document's ID if it was a replacement
        existing = mongo_access.users_collection.find_one({"email": "test.formateur@test.com"})
        if existing:
            user_data["_id"] = existing["_id"]
    
    yield user_data


@pytest.fixture
def test_student_user(mongo_access, doc_tracker):
    """Create a test student (formé) user."""
    user_data = {
        "email": "test.forme@test.com",
        "hashed_password": hash_password("testtest"),
        "is_active": True,
        "is_configured": True,
        "roles": ["Formé"],
        "organism_id": TEST_ORG_ID,
        "group_id": TEST_GROUP_ID,
        "created_at": datetime.utcnow()
    }
    # Use replace_one with upsert to handle existing test data
    result = mongo_access.users_collection.replace_one(
        {"email": "test.forme@test.com"},
        user_data,
        upsert=True
    )
    # Ensure _id is in user_data (do not track fixture users for cleanup)
    if result.upserted_id:
        user_data["_id"] = result.upserted_id
    else:
        # Get the existing document's ID if it was a replacement
        existing = mongo_access.users_collection.find_one({"email": "test.forme@test.com"})
        if existing:
            user_data["_id"] = existing["_id"]
    
    yield user_data


@pytest.fixture
def login_tokens(client, test_superadmin_user, test_admin_user, test_formateur_user, test_student_user):
    """
    Generate login tokens for all test users.
    
    Returns a dictionary with tokens for each user role.
    Waits between login attempts to avoid rate limiting (20 per minute limit).
    """
    tokens = {}
    users = {
        "superadmin": test_superadmin_user,
        "admin": test_admin_user,
        "formateur": test_formateur_user,
        "student": test_student_user
    }
    
    for idx, (role, user) in enumerate(users.items()):
        max_retries = 5
        retry_count = 0
        
        # Wait before each login attempt to avoid rate limiting (20 per minute = 3s per request)
        # time.sleep(3.5 * idx)
        
        while retry_count < max_retries:
            response = client.post(
                "/login/token",
                data={
                    "username": user["email"],
                    "password": "testtest"
                }
            )
            
            if response.status_code == 200:
                tokens[role] = response.json()["access_token"]
                break
            elif response.status_code == 429:
                # Rate limited, wait longer and retry
                retry_count += 1
                if retry_count < max_retries:
                    wait_time = 5 + (retry_count * 2)  # 5s, 7s, 9s, 11s, 13s
                    time.sleep(wait_time)
                else:
                    tokens[role] = None
            else:
                tokens[role] = None
                break
    
    return tokens


def get_auth_headers(token):
    """Get authorization headers for authenticated requests."""
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


# ============================================================================
# SAMPLE DATA FIXTURES
# ============================================================================

@pytest.fixture
def sample_session_data():
    """Generate sample session data."""
    return {
        "session_name": "Test Session",
        "description": "A test session for unit tests",
        "start_time": datetime.utcnow().isoformat(),
        "end_time": (datetime.utcnow() + timedelta(hours=2)).isoformat(),
        "formateur_name": "John Trainer",
        "formateur_id": str(ObjectId()),
        "participants": [str(ObjectId()), str(ObjectId())],
        "emails": ["student1@test.com", "student2@test.com"],
        "organization_id": str(ObjectId()),
        "group_id": str(ObjectId())
    }


@pytest.fixture
def sample_prompt_data():
    """Generate sample prompt data."""
    return {
        "user_prompt": "What is machine learning?",
        "answer": "Machine learning is a subset of AI...",
        "is_active": True,
        "model_used": "gpt-3.5-turbo"
    }


@pytest.fixture
def sample_comment_data():
    """Generate sample comment data."""
    return {
        "titre": "Great Session",
        "rating": 5,
        "contenu": "This was a great learning session!",
        "user_email": "test.forme@test.com"
    }


@pytest.fixture
def sample_organisation_data():
    """Generate sample organisation data."""
    return {
        "name": f"Test Organisation {datetime.utcnow().timestamp()}",
        "description": "A test organisation",
        "contact_email": "org@test.com",
        "phone": "+33123456789"
    }


@pytest.fixture
def sample_csv_data():
    """Generate sample CSV data for import."""
    return [
        {
            "Organisme": "Test Org",
            "Groupe": "Group A",
            "Formateur_NOM": "DUPONT",
            "Formateur_Prénom": "Jean",
            "Formateur_mail": "jean.dupont@test.com",
            "Eleve_NOM": "MARTIN",
            "Eleve_Prenom": "Marie",
            "Eleve_Mail": "marie.martin@test.com"
        }
    ]


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

@pytest.fixture
def assert_validation_error():
    """Helper to assert validation error responses."""
    def _assert(response, expected_status=422):
        assert response.status_code == expected_status
        data = response.json()
        assert "error" in data or "detail" in data
    return _assert


@pytest.fixture
def assert_authentication_error():
    """Helper to assert authentication error responses."""
    def _assert(response):
        assert response.status_code == 401
        data = response.json()
        assert "error" in data or "detail" in data
    return _assert


@pytest.fixture
def assert_not_found_error():
    """Helper to assert not found error responses."""
    def _assert(response):
        assert response.status_code == 404
        data = response.json()
        assert "error" in data or "detail" in data
    return _assert


# ============================================================================
# PYTEST MARKERS
# ============================================================================

def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line("markers", "auth: tests for authentication endpoints")
    config.addinivalue_line("markers", "users: tests for user management")
    config.addinivalue_line("markers", "sessions: tests for session management")
    config.addinivalue_line("markers", "prompts: tests for prompt operations")
    config.addinivalue_line("markers", "comments: tests for comment operations")
    config.addinivalue_line("markers", "videos: tests for video operations")
    config.addinivalue_line("markers", "images: tests for image operations")
    config.addinivalue_line("markers", "csv: tests for CSV import")
    config.addinivalue_line("markers", "errors: tests for error handling")
    config.addinivalue_line("markers", "performance: tests for rate limiting")
