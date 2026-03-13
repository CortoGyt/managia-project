#!/usr/bin/env python3
import sys
sys.path.insert(0, '/app')

from app.models.users_model import UserCreate
import json

# Test data from React app
test_data = {
    "email": "newuser@test.com",
    "roles": ["Admin"],
    "is_active": True,
    "organism_id": "org123",
    "group_id": None
}

try:
    user = UserCreate(**test_data)
    print("✓ Model validation SUCCESS!")
    print(json.dumps(user.model_dump(), indent=2, default=str))
except Exception as e:
    print("✗ Model validation FAILED!")
    print(f"Error type: {type(e).__name__}")
    print(f"Error: {e}")
