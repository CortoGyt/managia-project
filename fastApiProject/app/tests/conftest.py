"""
Pytest configuration and shared fixtures for API tests.
Optimized for speed and reliable authentication in CI environments.
"""

import pytest
import os
import time
from datetime import datetime, timedelta
from starlette.testclient import TestClient
from bson import ObjectId
import sys
from typing import Dict, List

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from main import app
from app.connector.connectorBDD import MongoAccess
from app.core.security import hash_password

# Constants for consistent testing
TEST_ORG_ID = ObjectId('69c2ab6efc63cb82d941e919')
TEST_GROUP_ID = ObjectId()

# ============================================================================
# DOCUMENT TRACKER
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
            if collection is not None:  # <--- THIS IS THE FIX
                collection.delete_many({"_id": {"$in": [ObjectId(id_str) for id_str in doc_ids]}})
        self.tracked_docs.clear()

# ============================================================================
# SESSION SCOPED FIXTURES (Run ONCE per test run)
# ============================================================================

@pytest.fixture(scope="session")
def mongo_access_session():
    """Shared MongoAccess for session-level setup."""
    return MongoAccess()

@pytest.fixture(scope="session", autouse=True)
def setup_test_users(mongo_access_session):
    """Creates all 4 test users once at the start of the session."""
    mongo = mongo_access_session
    
    test_users = [
        {"email": "test.superadmin@test.com", "roles": ["SuperAdmin"]},
        {"email": "test.admin@test.com", "roles": ["Admin"]},
        {"email": "test.formateur@test.com", "roles": ["Formateur"], "group_id": TEST_GROUP_ID},
        {"email": "test.forme@test.com", "roles": ["Formé"], "group_id": TEST_GROUP_ID},
    ]
    
    created_users = {}
    for user in test_users:
        user_data = {
            "email": user["email"],
            "hashed_password": hash_password("testtest"),
            "is_active": True,
            "is_configured": True,
            "roles": user["roles"],
            "organism_id": TEST_ORG_ID,
            "created_at": datetime.utcnow()
        }
        if "group_id" in user:
            user_data["group_id"] = user["group_id"]
            
        mongo.users_collection.replace_one({"email": user["email"]}, user_data, upsert=True)
        db_user = mongo.users_collection.find_one({"email": user["email"]})
        created_users[user["roles"][0].lower()] = db_user
        
    return created_users

@pytest.fixture(scope="session")
def client():
    return TestClient(app)

@pytest.fixture(scope="session")
def login_tokens(client, setup_test_users):
    """Logs in all users once. Drastically reduces test time."""
    tokens = {}
    for role_key, user in setup_test_users.items():
        # Mapping role name to your login_tokens keys
        key = "student" if role_key == "formé" else role_key
        
        response = client.post(
            "/login/token",
            data={"username": user["email"], "password": "testtest"}
        )
        if response.status_code == 200:
            tokens[key] = response.json()["access_token"]
    return tokens

@pytest.fixture
def test_superadmin_user():
    """Provides the credentials for the default superadmin."""
    return {
        "email": "test.superadmin@test.com",
        "password": "testtest"
    }

@pytest.fixture
def test_formateur_user():
    """Provides the credentials for a default trainer."""
    return {
        "email": "test.formateur@test.com",
        "password": "testtest"
    }

@pytest.fixture
def sample_comment_data():
    """Provides data for comment tests."""
    return {
        "content": "This is a test comment",
        "page_id": "test-page-123"
    }
# ============================================================================
# FUNCTION SCOPED FIXTURES (Run for EVERY test)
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
# HELPER FIXTURES (For use in tests)
# ============================================================================

@pytest.fixture
def superadmin_headers(login_tokens):
    return {"Authorization": f"Bearer {login_tokens.get('superadmin')}"}

@pytest.fixture
def sample_prompt_data():
    return {
        "user_prompt": "What is machine learning?",
        "answer": "Machine learning is...",
        "is_active": True,
        "model_used": "gpt-4o-mini"
    }