#!/usr/bin/env python3
"""Test script for generating password reset links for all user roles."""

import sys
from datetime import timedelta
from dotenv import load_dotenv

sys.path.insert(0, '/fastApiProject')
load_dotenv('/fastApiProject/.env')

from app.auth.oauth2 import create_session_token
from app.connector.connectorBDD import MongoAccess


def create_test_users():
    """Create test users with different roles"""
    try:
        db = MongoAccess().users_collection
        
        test_users = [
            {
                "email": "fake@superadmin.test",
                "name": "Super Admin User",
                "role": "SuperAdmin",
                "roles": ["SuperAdmin"],
                "organism_id": "org-123",
                "group_id": None
            },
            {
                "email": "fake@admin.test",
                "name": "Admin User",
                "role": "Admin",
                "roles": ["Admin"],
                "organism_id": "org-123",
                "group_id": None
            },
            {
                "email": "fake@formateur.test",
                "name": "Formateur User",
                "role": "Formateur",
                "roles": ["Formateur"],
                "organism_id": "org-123",
                "group_id": "group-456"
            },
            {
                "email": "fake@forme.test",
                "name": "Formé User",
                "role": "Formé",
                "roles": ["Formé"],
                "organism_id": "org-123",
                "group_id": "group-456"
            }
        ]
        
        created_users = []
        
        for user_data in test_users:
            db.delete_one({"email": user_data['email']})
            
            user_doc = {
                "email": user_data['email'],
                "name": user_data['name'],
                "hashed_password": "PENDING",
                "is_active": True,
                "is_configured": False,
                "roles": user_data['roles'],
                "organism_id": user_data['organism_id'],
                "group_id": user_data['group_id']
            }
            
            db.insert_one(user_doc)
            created_users.append(user_data)
        
        return created_users
        
    except Exception as e:
        print(f"Error creating users: {e}")
        return []


def generate_password_reset_token(email: str):
    """Generate a password reset token"""
    try:
        expires = timedelta(days=1)
        token = create_session_token(
            email=email,
            session_name="password_reset",
            expires_delta=expires
        )
        reset_link = f"http://localhost:3000/sign-up?session_token={token}"
        return token, reset_link
    except Exception:
        return None, None


def main():
    print("\n" + "=" * 100)
    print(f"{'ROLE':<15} | {'STATUS':<10} | {'LINK'}")
    print("=" * 100)
    
    test_users = create_test_users()
    
    if not test_users:
        print("❌ Failed to create test users")
        return False
    
    all_passed = True
    
    for user_data in test_users:
        token, reset_link = generate_password_reset_token(user_data['email'])
        
        if token and reset_link:
            status = "✓"
            print(f"{user_data['role']:<15} | {status:<10} | {reset_link}")
        else:
            status = "❌"
            print(f"{user_data['role']:<15} | {status:<10} | FAILED")
            all_passed = False
    
    print("=" * 100 + "\n")
    return all_passed


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
