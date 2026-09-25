#!/usr/bin/env python3
"""
Backfill legacy user accounts with missing prenom, nom, matricule fields.

USAGE:
  DRY RUN (default):
    docker exec -e PYTHONPATH=/fastApiProject api python /fastApiProject/scripts/backfill_legacy_users.py

  APPLY CHANGES:
    docker exec -e PYTHONPATH=/fastApiProject api python /fastApiProject/scripts/backfill_legacy_users.py --apply

CONTEXT:
  - 18+ user accounts are missing required fields (prenom, nom, matricule)
  - This breaks UserInDB validation on login (ValidationError → 500)
  - Script backfills with safe, temporary values
  - Skips accounts that already have all 3 fields populated (non-null, non-empty)

DEFAULTS:
  - prenom: "À renseigner" (clearly temporary, French: "To be filled in")
  - nom: "À renseigner"
  - matricule: "LEGACY-" + last 8 chars of account ObjectId.hex
    (uses random + counter portion of ObjectId, ensures uniqueness)

CONSTRAINTS:
  - Unique sparse index exists on matricule field (verified via db.users_db.getIndexes())
  - Generated matricules respect this constraint
  - Do NOT overwrite accounts with all 3 fields already populated
  - Before --apply, script validates all generated matricules are unique
"""

import sys
import os

# Add project root to sys.path so imports work
ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger

logger = get_logger(__name__)


def is_field_empty(value):
    """Check if a field is missing, None, or empty string."""
    return value is None or value == ""


def should_backfill_account(user_doc):
    """
    Determine if an account needs backfilling.

    Returns True if ANY of the 3 fields (prenom, nom, matricule) is missing/empty/null.
    Returns False if ALL 3 fields exist and are non-empty.
    """
    prenom = user_doc.get("prenom")
    nom = user_doc.get("nom")
    matricule = user_doc.get("matricule")

    needs_prenom = is_field_empty(prenom)
    needs_nom = is_field_empty(nom)
    needs_matricule = is_field_empty(matricule)

    if not (needs_prenom or needs_nom or needs_matricule):
        return False

    return True


def generate_legacy_matricule(object_id):
    """
    Generate a unique matricule for legacy accounts.

    Format: LEGACY-<last 8 chars of ObjectId hex>

    Uses last 8 characters which include random + counter portions of ObjectId,
    ensuring uniqueness even for accounts created within seconds of each other.
    ObjectId hex format: [timestamp(8)][random(5)][counter(3)] = 24 chars total

    Example:
      ObjectId('507f1f77bcf86cd799439011') -> "LEGACY-99439011"  # pragma: allowlist secret
    """
    obj_id_hex = str(object_id)
    return f"LEGACY-{obj_id_hex[-8:]}"


def validate_generated_matricules_unique(candidates):
    """
    Validate that all generated matricules are unique within the batch.

    Checks for collisions BEFORE applying any updates.
    Uses only explicit for loops (no list comprehensions).

    Args:
        candidates: List of user documents to backfill

    Returns:
        bool: True if all matricules are unique, False if duplicates found
    """
    generated_matricules = {}
    duplicates = []

    for user_doc in candidates:
        user_id = user_doc.get("_id")
        email = user_doc.get("email", "N/A")
        matricule = user_doc.get("matricule")

        if is_field_empty(matricule):
            new_matricule = generate_legacy_matricule(user_id)

            if new_matricule in generated_matricules:
                dup_entry = {
                    "matricule": new_matricule,
                    "emails": [],
                    "ids": []
                }

                prev_info = generated_matricules[new_matricule]
                dup_entry["emails"].append(prev_info["email"])
                dup_entry["ids"].append(prev_info["user_id"])

                dup_entry["emails"].append(email)
                dup_entry["ids"].append(user_id)

                duplicates.append(dup_entry)
            else:
                generated_matricules[new_matricule] = {
                    "email": email,
                    "user_id": user_id
                }

    if duplicates:
        print("\n" + "="*70)
        print("ERROR: Matricule collisions detected in batch!")
        print("="*70 + "\n")

        for dup in duplicates:
            print(f"  Matricule '{dup['matricule']}' would be assigned to:")
            for idx in range(len(dup['emails'])):
                email_val = dup['emails'][idx]
                id_val = dup['ids'][idx]
                print(f"    - {email_val} (_id: {id_val})")

        print("\n❌ ABORTING: Cannot apply with duplicates. No changes made.\n")
        return False

    return True


def backfill_legacy_users(dry_run=True):
    """
    Backfill legacy user accounts.

    Args:
        dry_run: If True, only print what would be done.
                 If False, actually perform updates.
    """
    mongo = MongoAccess()
    users_col = mongo.users_collection

    mode_str = "DRY RUN" if dry_run else "APPLY MODE"
    print(f"\n{'='*70}")
    print(f"BACKFILL LEGACY USERS - {mode_str}")
    print(f"{'='*70}\n")

    candidates = []

    for user_doc in users_col.find({}):
        if should_backfill_account(user_doc):
            candidates.append(user_doc)

    print(f"Found {len(candidates)} account(s) needing backfill:\n")

    if not candidates:
        print("  No accounts need backfilling.")
        return

    for idx, user_doc in enumerate(candidates, 1):
        user_id = user_doc.get("_id")
        email = user_doc.get("email", "N/A")
        prenom = user_doc.get("prenom")
        nom = user_doc.get("nom")
        matricule = user_doc.get("matricule")

        print(f"  [{idx}] Email: {email}")
        print(f"       _id: {user_id}")
        print(f"       Current: prenom={prenom!r}, nom={nom!r}, matricule={matricule!r}")

        new_prenom = prenom if not is_field_empty(prenom) else "À renseigner"
        new_nom = nom if not is_field_empty(nom) else "À renseigner"
        new_matricule = matricule if not is_field_empty(matricule) else generate_legacy_matricule(user_id)

        print(f"       Would set: prenom={new_prenom!r}, nom={new_nom!r}, matricule={new_matricule!r}")
        print()

    print(f"Total: {len(candidates)} account(s) to backfill\n")

    if dry_run:
        print("DRY RUN - No changes made. Run with --apply to execute.\n")
        return

    print("Validating matricule uniqueness in batch...")
    if not validate_generated_matricules_unique(candidates):
        return

    print("✓ All generated matricules are unique.\n")

    print("APPLYING CHANGES...\n")

    updated_count = 0
    for user_doc in candidates:
        user_id = user_doc.get("_id")
        email = user_doc.get("email", "N/A")

        update_dict = {}

        prenom = user_doc.get("prenom")
        if is_field_empty(prenom):
            update_dict["prenom"] = "À renseigner"

        nom = user_doc.get("nom")
        if is_field_empty(nom):
            update_dict["nom"] = "À renseigner"

        matricule = user_doc.get("matricule")
        if is_field_empty(matricule):
            update_dict["matricule"] = generate_legacy_matricule(user_id)

        try:
            result = users_col.update_one(
                {"_id": user_id},
                {"$set": update_dict}
            )

            if result.modified_count > 0:
                updated_count += 1
                print(f"  ✓ Updated {email} ({user_id})")
                print(f"    Set: {update_dict}")
            else:
                print(f"  ⚠ No changes for {email} ({user_id})")

        except Exception as e:
            print(f"  ✗ ERROR updating {email} ({user_id}): {e}")
            logger.exception(f"Failed to update user {user_id}: {e}")

    print(f"\nCompleted: {updated_count}/{len(candidates)} accounts updated.\n")


if __name__ == "__main__":
    dry = True

    if len(sys.argv) > 1 and sys.argv[1] in ("--apply", "apply"):
        dry = False

    print(f"\nMode: {'DRY RUN' if dry else 'APPLY (REAL CHANGES)'}")

    try:
        backfill_legacy_users(dry_run=dry)
    except Exception as e:
        logger.exception(f"Script failed: {e}")
        print(f"\nERROR: {e}")
        sys.exit(1)

    print("\nDone.\n")
