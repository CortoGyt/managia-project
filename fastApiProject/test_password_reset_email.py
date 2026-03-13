#!/usr/bin/env python3
"""
Test script to simulate password reset email sending for new users.
This script tests the full flow:
1. Create a user with PENDING password status
2. Generate a password reset token
3. Send a password reset email via Mailgun
"""

import os
import sys
import json
import requests
from datetime import timedelta
from dotenv import load_dotenv

# Add project to path
sys.path.insert(0, '/home/managia/AI-Education-Suite/fastApiProject')

load_dotenv('/home/managia/AI-Education-Suite/fastApiProject/.env')

from app.auth.oauth2 import create_session_token
from app.connector.connectorBDD import MongoAccess


def discover_mailgun_domain():
    """Discover the Mailgun sandbox domain from API"""
    api_key = os.getenv('MAILGUN_API_KEY')
    
    if not api_key:
        print("  ⚠ MAILGUN_API_KEY not set")
        return None, None
    
    # Try EU endpoint first
    for endpoint in ['https://api.eu.mailgun.net', 'https://api.mailgun.net']:
        try:
            print(f"  🔍 Querying {endpoint}/v3/domains...")
            response = requests.get(
                f"{endpoint}/v3/domains",
                auth=("api", api_key),
                timeout=5
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('items'):
                    for domain_info in data['items']:
                        domain = domain_info.get('name')
                        state = domain_info.get('state')
                        print(f"    ✓ Found domain: {domain} (state: {state})")
                        if state == 'active':
                            return domain, endpoint
        except Exception as e:
            print(f"    {endpoint}: {e}")
    
    return None, None


def create_test_user(email: str):
    """Create a test user with PENDING password status"""
    print(f"\n📝 Creating test user: {email}")
    
    try:
        db = MongoAccess().users_collection
        
        # Clean up if user exists
        db.delete_one({"email": email})
        print(f"  ✓ Cleaned up any existing user with this email")
        
        # Create new user with PENDING password
        test_user = {
            "email": email,
            "hashed_password": "PENDING",
            "is_active": True,
            "is_configured": False,
            "roles": ["Admin"],
            "organism_id": "test-org-123",
            "group_id": None
        }
        
        result = db.insert_one(test_user)
        print(f"  ✓ User created with ID: {result.inserted_id}")
        print(f"  ✓ Password status: PENDING")
        
        return True
        
    except Exception as e:
        print(f"  ❌ Error creating user: {e}")
        return False


def generate_reset_token(email: str):
    """Generate a password reset token"""
    print(f"\n🔑 Generating password reset token for: {email}")
    
    try:
        expires = timedelta(days=1)
        token = create_session_token(
            email=email,
            session_name="password_reset",
            expires_delta=expires
        )
        
        print(f"  ✓ Token generated successfully")
        print(f"  ✓ Token length: {len(token)} characters")
        
        # Generate the reset link
        reset_link = f"https://ai-explorer.tech/sign-up?session_token={token}"
        print(f"  ✓ Reset link: {reset_link[:80]}...")
        
        return token, reset_link
        
    except Exception as e:
        print(f"  ❌ Error generating token: {e}")
        return None, None


def send_password_reset_email(email: str, reset_link: str):
    """Send password reset email via Mailgun"""
    print(f"\n📧 Sending password reset email to: {email}")
    
    api_key = os.getenv('MAILGUN_API_KEY')
    
    if not api_key:
        print("  ❌ MAILGUN_API_KEY not configured")
        return False
    
    # Try to discover domain
    domain = os.getenv('MAILGUN_DOMAIN')
    endpoint = "https://api.eu.mailgun.net"
    
    if not domain:
        print("  🔍 Discovering Mailgun domain...")
        discovered_domain, discovered_endpoint = discover_mailgun_domain()
        if discovered_domain:
            domain = discovered_domain
            endpoint = discovered_endpoint
    
    if not domain:
        print("  ❌ Could not find Mailgun domain")
        print("\n  To fix this:")
        print("  1. Go to https://app.mailgun.com/app/account/security/api_keys")
        print("  2. Copy your sandbox domain (looks like: sandbox*.mailgun.org)")
        print("  3. Add to .env: MAILGUN_DOMAIN=your_sandbox_domain")
        return False
    
    print(f"  ✓ Using domain: {domain}")
    print(f"  ✓ Using endpoint: {endpoint}")
    
    # Prepare email content
    email_body = f"""
Bienvenue sur Ai Explorer!

Cliquez sur le lien ci-dessous pour configurer votre mot de passe:

{reset_link}

Ce lien expirera dans 24 heures.

Cordialement,
Équipe Ai Explorer
"""
    
    # Try to send with Mailgun
    mailgun_url = f"{endpoint}/v3/{domain}/messages"
    
    try:
        print(f"  📡 Sending to: {mailgun_url}")
        response = requests.post(
            mailgun_url,
            auth=("api", api_key),
            timeout=10,
            data={
                "from": f"Ai Explorer <noreply@{domain}>",
                "to": email,
                "subject": "Configurer votre mot de passe - Bienvenue",
                "text": email_body
            }
        )
        
        print(f"  📡 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"  ✓ Email sent successfully!")
            print(f"  ✓ Message ID: {result.get('id')}")
            return True
        else:
            print(f"  ❌ Failed to send email")
            print(f"  Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"  ❌ Exception while sending email: {e}")
        return False


def main():
    print("=" * 70)
    print("PASSWORD RESET EMAIL TEST SCRIPT")
    print("=" * 70)
    
    # Configuration
    test_email = "test@example.com"
    
    # Step 1: Create user
    if not create_test_user(test_email):
        print("\n❌ Test failed: Could not create user")
        return False
    
    # Step 2: Generate token
    token, reset_link = generate_reset_token(test_email)
    if not token or not reset_link:
        print("\n❌ Test failed: Could not generate token")
        return False
    
    # Step 3: Send email
    success = send_password_reset_email(test_email, reset_link)
    
    # Summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    print(f"Test Email: {test_email}")
    print(f"User Created: ✓")
    print(f"Token Generated: ✓")
    print(f"Email Sent: {'✓' if success else '❌'}")
    print("=" * 70)
    
    if success:
        print("\n✅ All tests passed! Password reset email flow is working.")
        return True
    else:
        print("\n❌ Email sending failed. Check Mailgun configuration.")
        print("\nTroubleshooting tips:")
        print("1. Verify MAILGUN_API_KEY is set in .env")
        print("2. Verify the domain is configured in your Mailgun account")
        print("3. If using sandbox domain, ensure test email is on authorized list")
        print("4. Check Mailgun account has remaining quota")
        return False


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
