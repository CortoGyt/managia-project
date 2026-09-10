"""
QA Fixture: Matricule Disambiguation Test Data

Creates 2+ test users with identical nom+prenom but different matricules.
Tests visibility in:
  - Formateur dropdown (AdminSessionsManagement, Inscription-Form)
  - User search/listing (users-management.tsx)

Usage:
  @pytest.mark.matricule
  def test_duplicate_name_matricule_search(client, matricule_disambiguation_users):
      user1, user2 = matricule_disambiguation_users
      # Both display as "Jean Dupont" but with different matricules in dropdown/search
"""


import pytest

# ============================================================================
# SMOKE TEST
# ============================================================================

@pytest.mark.matricule
def test_matricule_disambiguation_users_fixture_smoke(matricule_disambiguation_users):
    """
    Smoke test: Verify matricule_disambiguation_users fixture returns expected structure.

    Validates:
    - Returns tuple of length 2
    - Both are dicts (MongoDB docs) with _id, email, nom, prenom, matricule
    - nom and prenom are identical across both
    - matricules are different
    """
    # Validate tuple structure
    assert isinstance(matricule_disambiguation_users, tuple), "Fixture should return tuple"
    assert len(matricule_disambiguation_users) == 2, f"Expected 2 users, got {len(matricule_disambiguation_users)}"

    user1, user2 = matricule_disambiguation_users

    # Validate user1 structure
    assert isinstance(user1, dict), "user1 should be dict"
    assert "_id" in user1, "user1 missing _id"
    assert "email" in user1, "user1 missing email"
    assert "nom" in user1, "user1 missing nom"
    assert "prenom" in user1, "user1 missing prenom"
    assert "matricule" in user1, "user1 missing matricule"

    # Validate user2 structure
    assert isinstance(user2, dict), "user2 should be dict"
    assert "_id" in user2, "user2 missing _id"
    assert "email" in user2, "user2 missing email"
    assert "nom" in user2, "user2 missing nom"
    assert "prenom" in user2, "user2 missing prenom"
    assert "matricule" in user2, "user2 missing matricule"

    # Validate identical nom+prenom
    assert user1["nom"] == user2["nom"], f"Names should match: {user1['nom']} vs {user2['nom']}"
    assert user1["nom"] == "Dupont", f"Expected nom='Dupont', got '{user1['nom']}'"
    assert user1["prenom"] == user2["prenom"], f"Prenoms should match: {user1['prenom']} vs {user2['prenom']}"
    assert user1["prenom"] == "Jean", f"Expected prenom='Jean', got '{user1['prenom']}'"

    # Validate different matricules
    assert user1["matricule"] != user2["matricule"], "Matricules should be different"
    assert user1["matricule"] == "TEST-FO-DUP-001", f"user1 matricule mismatch: {user1['matricule']}"
    assert user2["matricule"] == "TEST-FO-DUP-002", f"user2 matricule mismatch: {user2['matricule']}"

    # Validate different emails (they were created with different emails)
    assert user1["email"] != user2["email"], "Emails should be different"

    print("\n[OK] SMOKE TEST PASSED: matricule_disambiguation_users fixture structure valid")
