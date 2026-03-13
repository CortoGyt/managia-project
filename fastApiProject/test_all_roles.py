#!/usr/bin/env python3
"""
Comprehensive test script for password reset email simulation.
Tests all user roles without requiring Mailgun credentials.
Simulates email sending for testing purposes.
"""

import os
import sys
import json
from datetime import timedelta
from dotenv import load_dotenv

# Add project to path
sys.path.insert(0, '/home/managia/AI-Education-Suite/fastApiProject')

load_dotenv('/home/managia/AI-Education-Suite/fastApiProject/.env')

from app.auth.oauth2 import create_session_token
from app.connector.connectorBDD import MongoAccess


class EmailSimulator:
    """Simulates email sending without requiring actual Mailgun credentials"""
    
    def __init__(self):
        self.sent_emails = []
    
    def send(self, to_email: str, subject: str, body: str) -> bool:
        """Simulate sending an email"""
        email_record = {
            "to": to_email,
            "subject": subject,
            "body": body,
            "timestamp": str(timedelta(days=0))
        }
        self.sent_emails.append(email_record)
        return True
    
    def display_email(self, email_record: dict):
        """Display email in a nice format"""
        print("\n" + "=" * 70)
        print("📧 EMAIL SENT (SIMULATED)")
        print("=" * 70)
        print(f"To:      {email_record['to']}")
        print(f"Subject: {email_record['subject']}")
        print("Body:")
        print("-" * 70)
        print(email_record['body'])
        print("=" * 70)
    
    def show_all(self):
        """Display all simulated emails"""
        print("\n\n" + "=" * 70)
        print("📬 ALL SIMULATED EMAILS")
        print("=" * 70)
        for i, email in enumerate(self.sent_emails, 1):
            print(f"\n--- Email #{i} ---")
            print(f"To:      {email['to']}")
            print(f"Subject: {email['subject']}")
            print(f"Preview: {email['body'][:100]}...")


# Global email simulator
email_simulator = EmailSimulator()


def create_test_users():
    """Create test users with different roles"""
    print("\n📝 Creating test users with different roles...\n")
    
    try:
        db = MongoAccess().users_collection
        
        # Define test users
        test_users = [
            {
                "email": "admin@test.com",
                "name": "Admin User",
                "role": "Admin",
                "roles": ["Admin"],
                "organism_id": "org-123",
                "group_id": None
            },
            {
                "email": "formateur@test.com",
                "name": "Formateur User",
                "role": "Formateur",
                "roles": ["Formateur"],
                "organism_id": "org-123",
                "group_id": "group-456"
            },
            {
                "email": "forme@test.com",
                "name": "Formé User",
                "role": "Formé",
                "roles": ["Formé"],
                "organism_id": "org-123",
                "group_id": "group-456"
            },
            {
                "email": "superadmin@test.com",
                "name": "Super Admin User",
                "role": "SuperAdmin",
                "roles": ["SuperAdmin"],
                "organism_id": "org-123",
                "group_id": None
            }
        ]
        
        created_users = []
        
        for user_data in test_users:
            # Clean up if user exists
            db.delete_one({"email": user_data['email']})
            
            # Create new user with PENDING password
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
            
            result = db.insert_one(user_doc)
            created_users.append(user_data)
            
            print(f"  ✓ Created {user_data['role']:12} - {user_data['email']:25} (ID: {result.inserted_id})")
        
        return created_users
        
    except Exception as e:
        print(f"  ❌ Error creating users: {e}")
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
        
    except Exception as e:
        print(f"  ❌ Error generating token: {e}")
        return None, None


def simulate_password_reset_email(email: str, reset_link: str) -> bool:
    """Simulate sending a password reset email"""
    
    email_body = f"""
Bienvenue sur Ai Explorer!

Cliquez sur le lien ci-dessous pour configurer votre mot de passe:

{reset_link}

Ce lien expirera dans 24 heures.

Cordialement,
Équipe Ai Explorer
"""
    
    success = email_simulator.send(
        to_email=email,
        subject="Configurer votre mot de passe - Bienvenue",
        body=email_body
    )
    
    return success


def test_user_password_reset(user_data: dict):
    """Test password reset flow for a user"""
    
    print(f"\n{'=' * 70}")
    print(f"Testing: {user_data['role'].upper()} ({user_data['email']})")
    print(f"{'=' * 70}")
    
    # Step 1: Generate token
    print(f"\n🔑 Generating password reset token...")
    token, reset_link = generate_password_reset_token(user_data['email'])
    
    if not token or not reset_link:
        print(f"  ❌ Failed to generate token")
        return False
    
    print(f"  ✓ Token generated")
    
    # Step 2: Display the link clearly for manual testing
    print(f"\n{'🔗 PASSWORD RESET LINK (Copy and paste in your browser):'.upper()}")
    print(f"{reset_link}")
    print(f"\n📋 QUICK COPY:")
    print(f"   Email: {user_data['email']}")
    print(f"   Token expires in: 24 hours")
    
    # Step 3: Simulate email sending (just for logging purposes)
    print(f"\n📧 Recording password reset email (simulated)...")
    success = simulate_password_reset_email(user_data['email'], reset_link)
    
    if success:
        print(f"  ✓ Email recorded")
        return True
    else:
        print(f"  ❌ Failed to record email")
        return False


def main():
    print("\n" + "=" * 70)
    print("PASSWORD RESET LINK GENERATOR - Manual Browser Testing")
    print("=" * 70)
    print("\n📌 INSTRUCTIONS:")
    print("   1. Copy each password reset link below")
    print("   2. Paste it into your browser address bar")
    print("   3. You'll be redirected to the sign-up page")
    print("   4. Change the password for that user")
    print("\n" + "=" * 70)
    
    # Step 1: Create test users
    test_users = create_test_users()
    
    if not test_users:
        print("\n❌ Failed to create test users")
        return False
    
    # Step 2: Generate and display reset links for each user
    print(f"\n{'=' * 70}")
    print("PASSWORD RESET LINKS")
    print(f"{'=' * 70}")
    
    all_passed = True
    test_results = []
    
    for user_data in test_users:
        success = test_user_password_reset(user_data)
        test_results.append({
            "role": user_data['role'],
            "email": user_data['email'],
            "success": success
        })
        
        if not success:
            all_passed = False
    
    # Step 3: Display summary table
    print(f"\n\n{'=' * 70}")
    print("GENERATED LINKS SUMMARY")
    print(f"{'=' * 70}")
    
    print(f"\n{'Role':<15} {'Email':<25} {'Status':<10}")
    print("-" * 70)
    
    for result in test_results:
        status = "✓ READY" if result['success'] else "❌ FAILED"
        print(f"{result['role']:<15} {result['email']:<25} {status:<10}")
    
    # Step 4: Show all generated links
    print(f"\n\n{'=' * 70}")
    print("ALL LINKS GENERATED")
    print(f"{'=' * 70}\n")
    email_simulator.show_all()
    
    # Final summary
    print(f"\n{'=' * 70}")
    if all_passed:
        print("✅ ALL LINKS GENERATED SUCCESSFULLY!")
        print(f"\n✓ Created {len(test_users)} test users")
        print(f"✓ Generated {len(test_results)} password reset links")
        print(f"\nYou can now test the password reset by:")
        print(f"  1. Copying each link from above")
        print(f"  2. Pasting in your browser")
        print(f"  3. Testing the sign-up/password change flow")
    else:
        print("❌ SOME LINKS FAILED TO GENERATE")
    
    print(f"{'=' * 70}\n")
    
    return all_passed


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
