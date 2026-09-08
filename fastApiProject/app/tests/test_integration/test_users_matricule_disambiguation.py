"""
Test: Users Matricule Disambiguation - Backend API Validation

Tests that the backend correctly handles users with identical nom+prenom but distinct matricules,
ensuring no data collision, swapping, or merging occurs across:
  - GET /users/management/formaturs
  - GET /users/management/accessible

This validates the precondition for frontend search/display to work correctly.

Scenario: Two Formateur users both named "Jean Dupont" but with different matricules
  - User 1: Jean Dupont, matricule="TEST-FO-DUP-001"
  - User 2: Jean Dupont, matricule="TEST-FO-DUP-002"
"""

import pytest
import json
from fastApiProject.app.tests.test_integration.test_users_qa_scaffolding import matricule_disambiguation_users


class TestFormateursEndpoint:
    """GET /users/management/formaturs - Formateur role filtering"""

    def test_formaturs_both_users_appear_as_distinct_entries(
        self, client, login_tokens, matricule_disambiguation_users
    ):
        """
        Assert both duplicate-name users appear in /formaturs response as separate entries.

        Validates:
        - Both users are returned (not silently merged)
        - Each has distinct _id and email
        - Response is correctly formatted
        """
        user1_doc, user2_doc = matricule_disambiguation_users

        # Use SuperAdmin token to access all formaturs across orgs
        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        response = client.get("/users/management/formaturs", headers=headers)

        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"

        users = response.json()
        assert isinstance(users, list), "Response should be list of users"

        # Find our two test users by email
        user1_resp = next((u for u in users if u["email"] == user1_doc["email"]), None)
        user2_resp = next((u for u in users if u["email"] == user2_doc["email"]), None)

        assert user1_resp is not None, f"User 1 (email={user1_doc['email']}) not found in response"
        assert user2_resp is not None, f"User 2 (email={user2_doc['email']}) not found in response"

        # Verify they are distinct (different _id)
        assert user1_resp["id"] != user2_resp["id"], "Users should have different IDs despite same name"

        print("\n[OK] Both users appear as distinct entries in /formaturs response")
        print(f"   User 1 ID: {user1_resp['id']}")
        print(f"   User 2 ID: {user2_resp['id']}")

    def test_formaturs_matricule_correctly_attributed_per_user(
        self, client, login_tokens, matricule_disambiguation_users
    ):
        """
        Assert each user has the correct matricule (not swapped, merged, or missing).

        Validates:
        - User 1 has matricule="TEST-FO-DUP-001"
        - User 2 has matricule="TEST-FO-DUP-002"
        - Both matricules are present (not null/missing)
        """
        user1_doc, user2_doc = matricule_disambiguation_users

        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        response = client.get("/users/management/formaturs", headers=headers)
        assert response.status_code == 200

        users = response.json()

        user1_resp = next((u for u in users if u["email"] == user1_doc["email"]), None)
        user2_resp = next((u for u in users if u["email"] == user2_doc["email"]), None)

        # Assert both found
        assert user1_resp is not None and user2_resp is not None

        # Assert correct matricules
        assert user1_resp["matricule"] == user1_doc["matricule"], \
            f"User 1 matricule mismatch: expected '{user1_doc['matricule']}', got '{user1_resp.get('matricule')}'"

        assert user2_resp["matricule"] == user2_doc["matricule"], \
            f"User 2 matricule mismatch: expected '{user2_doc['matricule']}', got '{user2_resp.get('matricule')}'"

        # Assert neither is null/missing
        assert user1_resp["matricule"] is not None, "User 1 matricule should not be null"
        assert user2_resp["matricule"] is not None, "User 2 matricule should not be null"

        print("\n[OK] Matricules correctly attributed per user in /formaturs:")
        print(f"   User 1 ({user1_resp['email']}): matricule={user1_resp['matricule']}")
        print(f"   User 2 ({user2_resp['email']}): matricule={user2_resp['matricule']}")

    def test_formaturs_both_have_duplicate_name(
        self, client, login_tokens, matricule_disambiguation_users
    ):
        """
        Confirm the duplicate-name scenario is actually in the data:
        both users have nom="Dupont" and prenom="Jean".

        Validates:
        - Fixture correctly created identical name scenario
        - Endpoint returns these name fields intact
        """
        user1_doc, user2_doc = matricule_disambiguation_users

        headers = {"Authorization": f"Bearer {login_tokens['superadmin']}"}

        response = client.get("/users/management/formaturs", headers=headers)
        assert response.status_code == 200

        users = response.json()

        user1_resp = next((u for u in users if u["email"] == user1_doc["email"]), None)
        user2_resp = next((u for u in users if u["email"] == user2_doc["email"]), None)

        assert user1_resp is not None and user2_resp is not None

        # Assert identical names
        assert user1_resp["nom"] == user1_doc["nom"], f"User 1 nom mismatch"
        assert user1_resp["prenom"] == user1_doc["prenom"], f"User 1 prenom mismatch"

        assert user2_resp["nom"] == user2_doc["nom"], f"User 2 nom mismatch"
        assert user2_resp["prenom"] == user2_doc["prenom"], f"User 2 prenom mismatch"

        # Confirm they are identical
        assert user1_resp["nom"] == user2_resp["nom"], "Users should have identical nom"
        assert user1_resp["prenom"] == user2_resp["prenom"], "Users should have identical prenom"

        print("\n[OK] Both users have identical nom/prenom (confirming duplicate-name scenario):")
        print(f"   User 1: {user1_resp['prenom']} {user1_resp['nom']}")
        print(f"   User 2: {user2_resp['prenom']} {user2_resp['nom']}")


class TestAccessibleUsersEndpoint:
    """GET /users/management/accessible - Accessible users for current user's org/group"""

    def test_accessible_both_users_appear_as_distinct_entries(
        self, client, login_tokens, matricule_disambiguation_users
    ):
        """
        Assert both duplicate-name users appear in /management/accessible as separate entries.

        Validates:
        - Both users are returned (not merged)
        - Each has distinct _id and email
        - Response includes enhanced fields (organism_name, group_names)
        """
        user1_doc, user2_doc = matricule_disambiguation_users

        # Use Admin token (can access users in their own org)
        headers = {"Authorization": f"Bearer {login_tokens['admin']}"}

        response = client.get("/users/management/accessible", headers=headers)

        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"

        users = response.json()
        assert isinstance(users, list), "Response should be list of users"

        # Find our two test users by email
        user1_resp = next((u for u in users if u["email"] == user1_doc["email"]), None)
        user2_resp = next((u for u in users if u["email"] == user2_doc["email"]), None)

        assert user1_resp is not None, f"User 1 not found in /accessible response"
        assert user2_resp is not None, f"User 2 not found in /accessible response"

        # Verify they are distinct (different _id)
        assert user1_resp["id"] != user2_resp["id"], "Users should have different IDs despite same name"

        # Verify enhanced fields exist
        assert "organism_name" in user1_resp, "Should include organism_name"
        assert "group_names" in user1_resp, "Should include group_names"
        assert "organism_name" in user2_resp, "Should include organism_name"
        assert "group_names" in user2_resp, "Should include group_names"

        print("\n[OK] Both users appear as distinct entries in /accessible response")
        print(f"   User 1 ID: {user1_resp['id']}")
        print(f"   User 2 ID: {user2_resp['id']}")

    def test_accessible_matricule_correctly_attributed_per_user(
        self, client, login_tokens, matricule_disambiguation_users
    ):
        """
        Assert each user in /accessible has the correct matricule (not swapped or merged).

        Validates:
        - User 1 has correct matricule from fixture
        - User 2 has correct matricule from fixture
        - Neither is null/missing/swapped
        """
        user1_doc, user2_doc = matricule_disambiguation_users

        headers = {"Authorization": f"Bearer {login_tokens['admin']}"}

        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200

        users = response.json()

        user1_resp = next((u for u in users if u["email"] == user1_doc["email"]), None)
        user2_resp = next((u for u in users if u["email"] == user2_doc["email"]), None)

        assert user1_resp is not None and user2_resp is not None

        # Assert correct matricules
        assert user1_resp["matricule"] == user1_doc["matricule"], \
            f"User 1 matricule mismatch: expected '{user1_doc['matricule']}', got '{user1_resp.get('matricule')}'"

        assert user2_resp["matricule"] == user2_doc["matricule"], \
            f"User 2 matricule mismatch: expected '{user2_doc['matricule']}', got '{user2_resp.get('matricule')}'"

        # Assert neither is null/missing
        assert user1_resp["matricule"] is not None, "User 1 matricule should not be null"
        assert user2_resp["matricule"] is not None, "User 2 matricule should not be null"

        print("\n[OK] Matricules correctly attributed per user in /accessible:")
        print(f"   User 1 ({user1_resp['email']}): matricule={user1_resp['matricule']}")
        print(f"   User 2 ({user2_resp['email']}): matricule={user2_resp['matricule']}")

    def test_accessible_backend_returns_both_distinctly_precondition_for_frontend_search(
        self, client, login_tokens, matricule_disambiguation_users
    ):
        """
        Confirm backend returns both users distinctly, validating the precondition for
        frontend client-side search/filtering to work correctly.

        NOTE: This test does NOT simulate frontend search logic (which filters on email, nom, prenom, matricule).
        It only validates that the backend returns both users as separate entries, which is the
        prerequisite for any frontend search to work at all.

        If the backend merges/loses one user, no client-side search can recover it.
        """
        user1_doc, user2_doc = matricule_disambiguation_users

        headers = {"Authorization": f"Bearer {login_tokens['admin']}"}

        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200

        users = response.json()

        # Count how many of our test users appear
        matching_users = [
            u for u in users
            if u["email"] in [user1_doc["email"], user2_doc["email"]]
        ]

        assert len(matching_users) == 2, \
            f"Expected exactly 2 matching users, got {len(matching_users)}. " \
            f"Backend must return both distinctly for frontend search to work."

        # Verify they have different emails (distinct records)
        emails = {u["email"] for u in matching_users}
        assert len(emails) == 2, "Users should have different emails"

        print("\n[OK] Backend returns both users distinctly (precondition for frontend search):")
        print(f"   Found {len(matching_users)} users")
        print(f"   Distinct emails: {emails}")


class TestMatriculeDataIntegrity:
    """Explicit no data collision test - validates data is never lost/merged"""

    def test_both_users_have_distinct_ids_despite_identical_names(
        self, client, login_tokens, matricule_disambiguation_users
    ):
        """
        Assert that despite identical nom+prenom, each user has a distinct _id.

        This validates that MongoDB ObjectIds are correctly preserved and returned,
        i.e., no accidental merging or de-duplication by name is happening server-side.
        """
        user1_doc, user2_doc = matricule_disambiguation_users

        headers = {"Authorization": f"Bearer {login_tokens['admin']}"}

        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200

        users = response.json()

        user1_resp = next((u for u in users if u["email"] == user1_doc["email"]), None)
        user2_resp = next((u for u in users if u["email"] == user2_doc["email"]), None)

        assert user1_resp is not None and user2_resp is not None

        # Get fixture data (as strings for comparison)
        user1_fixture_id = str(user1_doc["_id"])
        user2_fixture_id = str(user2_doc["_id"])

        # Assert API returns the correct IDs for each user
        assert user1_resp["id"] == user1_fixture_id, \
            f"User 1 ID mismatch: expected {user1_fixture_id}, got {user1_resp['id']}"
        assert user2_resp["id"] == user2_fixture_id, \
            f"User 2 ID mismatch: expected {user2_fixture_id}, got {user2_resp['id']}"

        # Assert they are different
        assert user1_fixture_id != user2_fixture_id, "Fixture should create distinct IDs"
        assert user1_resp["id"] != user2_resp["id"], "API should return distinct IDs"

        print("\n[SUCCESS] Both users have distinct _id values despite identical names:")
        print(f"   User 1 ID: {user1_resp['id']}")
        print(f"   User 2 ID: {user2_resp['id']}")

    def test_matricule_never_null_missing_for_either_user(
        self, client, login_tokens, matricule_disambiguation_users
    ):
        """
        Assert that matricule is never null/missing for either user.

        A common bug pattern would be:
        - One user's matricule is correct
        - The other user's matricule is null/missing (lost during fetching/serialization)

        This test validates that both are present and non-null.
        """
        user1_doc, user2_doc = matricule_disambiguation_users

        # Test both endpoints
        for endpoint_name, endpoint_path, role_key in [
            ("formaturs", "/users/management/formaturs", "superadmin"),
            ("accessible", "/users/management/accessible", "admin"),
        ]:
            headers = {"Authorization": f"Bearer {login_tokens[role_key]}"}

            response = client.get(endpoint_path, headers=headers)
            assert response.status_code == 200, f"{endpoint_name} returned {response.status_code}"

            users = response.json()

            user1_resp = next((u for u in users if u["email"] == user1_doc["email"]), None)
            user2_resp = next((u for u in users if u["email"] == user2_doc["email"]), None)

            assert user1_resp is not None, f"User 1 not found in {endpoint_name}"
            assert user2_resp is not None, f"User 2 not found in {endpoint_name}"

            # Assert matricule field exists and is not null
            assert "matricule" in user1_resp, f"User 1 missing 'matricule' field in {endpoint_name}"
            assert "matricule" in user2_resp, f"User 2 missing 'matricule' field in {endpoint_name}"

            assert user1_resp["matricule"] is not None, f"User 1 matricule is null in {endpoint_name}"
            assert user2_resp["matricule"] is not None, f"User 2 matricule is null in {endpoint_name}"

            print(f"\n[SUCCESS] {endpoint_name} endpoint: both matricules present (not null/missing)")
            print(f"   User 1 matricule: {user1_resp['matricule']}")
            print(f"   User 2 matricule: {user2_resp['matricule']}")

    def test_matricule_never_swapped_between_users(
        self, client, login_tokens, matricule_disambiguation_users
    ):
        """
        Assert that matricules are not swapped between users (a subtle but serious bug).

        Validates:
        - Each user has their OWN matricule, not the other user's
        - Specifically: email-to-matricule mapping is preserved
        """
        user1_doc, user2_doc = matricule_disambiguation_users

        headers = {"Authorization": f"Bearer {login_tokens['admin']}"}

        response = client.get("/users/management/accessible", headers=headers)
        assert response.status_code == 200

        users = response.json()

        user1_resp = next((u for u in users if u["email"] == user1_doc["email"]), None)
        user2_resp = next((u for u in users if u["email"] == user2_doc["email"]), None)

        assert user1_resp is not None and user2_resp is not None

        fixture_user1_email = user1_doc["email"]
        fixture_user1_matricule = user1_doc["matricule"]
        fixture_user2_email = user2_doc["email"]
        fixture_user2_matricule = user2_doc["matricule"]

        # Assert no swap: User 1's response has User 1's matricule, not User 2's
        assert user1_resp["matricule"] == fixture_user1_matricule, \
            f"User 1 matricule swapped: expected {fixture_user1_matricule}, got {user1_resp['matricule']}"
        assert user1_resp["matricule"] != fixture_user2_matricule, \
            f"User 1 has User 2's matricule! Expected {fixture_user1_matricule}, got {user1_resp['matricule']}"

        # Assert no swap: User 2's response has User 2's matricule, not User 1's
        assert user2_resp["matricule"] == fixture_user2_matricule, \
            f"User 2 matricule swapped: expected {fixture_user2_matricule}, got {user2_resp['matricule']}"
        assert user2_resp["matricule"] != fixture_user1_matricule, \
            f"User 2 has User 1's matricule! Expected {fixture_user2_matricule}, got {user2_resp['matricule']}"

        print("\n[SUCCESS] Matricules are not swapped between users:")
        print(f"   {fixture_user1_email} → {user1_resp['matricule']} [OK]")
        print(f"   {fixture_user2_email} → {user2_resp['matricule']} [OK]")
