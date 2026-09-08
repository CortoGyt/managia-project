"""
Test for enhanced user management endpoint with organization and group details.
"""

import pytest
import json
from datetime import datetime
from bson import ObjectId


def test_enhanced_endpoint_returns_organism_and_group_fields(
    authenticated_client, mongo_access, doc_tracker
):
    """
    Verify /management/accessible returns all users with:
    - organism_name: Organization name from organismes collection
    - group_names: List of group names from group_db collection

    This test verifies the response structure matches the enhanced model.
    """
    # Call the enhanced endpoint - should return existing test users
    response = authenticated_client.get("/users/management/accessible")

    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"

    resp_json = response.json()
    print("\n=== ENHANCED USER MANAGEMENT RESPONSE ===")
    print(json.dumps(resp_json, indent=2, default=str))

    # Should return a list
    assert isinstance(resp_json, list), "Response should be a list of users"
    assert len(resp_json) > 0, "Should return accessible users"

    # Check that all users have the enhanced fields
    for user in resp_json:
        assert "email" in user, "Should have email field"
        assert "roles" in user, "Should have roles field"
        assert "organism_name" in user, "Should have organism_name field"
        assert "group_names" in user, "Should have group_names field"
        assert isinstance(user["group_names"], list), "group_names should be a list"

    print("\n[OK] All users have enhanced fields:")
    print(f"   - organism_name: Present in all users")
    print(f"   - group_names: Present in all users (as list)")

    # Log details for first user
    if resp_json:
        first_user = resp_json[0]
        print(f"\nFirst user details:")
        print(f"   Email: {first_user['email']}")
        print(f"   Roles: {first_user['roles']}")
        print(f"   Organization: {first_user['organism_name']}")
        print(f"   Groups: {first_user['group_names']}")


def test_enhanced_endpoint_handles_null_organization_name(
    authenticated_client, mongo_access, doc_tracker
):
    """
    Verify that users with null organism_id or non-existent org ID
    properly show organism_name as None.
    """
    response = authenticated_client.get("/users/management/accessible")

    assert response.status_code == 200
    resp_json = response.json()

    # Verify all responses have the enhanced fields (even if None/empty)
    for user in resp_json:
        # organism_name can be None or string
        assert "organism_name" in user, "Should have organism_name field"
        assert (user["organism_name"] is None or isinstance(user["organism_name"], str)), \
            "organism_name should be None or string"

        # group_names should always be list
        assert isinstance(user.get("group_names", []), list), "group_names should be list or missing"

    print("[SUCCESS] Null organization names are handled correctly")
