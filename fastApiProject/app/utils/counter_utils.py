"""
Utilities for atomic counter management and matricule generation.
Handles scoped counters per (org_code, initials) pair.
"""

import unicodedata
from datetime import datetime, timezone

from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


def normalize_initials(prenom: str, nom: str) -> str:
    """
    Extract and normalize initials from first and last names.

    Strips accents/diacritics and returns uppercase initials.

    Args:
        prenom: First name (may contain accents, e.g., "Thierry", "José")
        nom: Last name (may contain accents, e.g., "Margoulin", "García")

    Returns:
        str: Two-character uppercase initials (e.g., "TM", "JG")

    Example:
        normalize_initials("Thierry", "Margoulin") -> "TM"
        normalize_initials("José", "García") -> "JG"
    """
    def strip_accents(text: str) -> str:
        """Remove accents and diacritics from text."""
        nfkd = unicodedata.normalize('NFKD', text)
        ascii_text = nfkd.encode('ascii', 'ignore').decode('utf-8')
        return ascii_text.strip()

    prenom_clean = strip_accents(prenom)
    nom_clean = strip_accents(nom)

    # Ensure we have at least one character from each
    prenom_initial = prenom_clean[0].upper() if prenom_clean else "X"
    nom_initial = nom_clean[0].upper() if nom_clean else "X"

    return f"{prenom_initial}{nom_initial}"


def get_next_matricule_sequence(org_code: str, initials: str) -> int:
    """
    Atomically increments and returns the next matricule sequence number.

    Uses MongoDB atomic find_one_and_update to ensure thread-safe increment
    for a given (org_code, initials) pair. Creates counter document on first call.

    Args:
        org_code: Organization code (e.g., "ISEN", "ESTACA", "SYSADMIN")
        initials: Two-character uppercase initials (e.g., "TM", "LG")

    Returns:
        int: Next sequence number (1 for first user, 2 for second, etc.)

    Raises:
        DatabaseException: If MongoDB operation fails

    Example:
        seq1 = get_next_matricule_sequence("ISEN", "TM")  # Returns 1
        seq2 = get_next_matricule_sequence("ISEN", "TM")  # Returns 2
        seq3 = get_next_matricule_sequence("ISEN", "LG")  # Returns 1 (different initials)
    """
    mongo = MongoAccess()
    counters_col = mongo.db["counters_db"]

    counter_id = f"{org_code}_{initials}"

    try:
        result = counters_col.find_one_and_update(
            filter={"_id": counter_id},
            update={
                "$inc": {"seq": 1},
                "$set": {
                    "org_code": org_code,
                    "initials": initials,
                    "last_updated": datetime.now(timezone.utc)
                }
            },
            upsert=True,
            return_document=True  # Return updated document
        )

        sequence = result.get("seq", 1)
        logger.debug(f"Counter incremented: {counter_id} -> seq={sequence}")
        return sequence

    except PyMongoError as e:
        logger.exception(f"Error incrementing counter for {counter_id}")
        raise


def generate_matricule(organisme_code: str, prenom: str, nom: str) -> str:
    """
    Generates a unique matricule in format: ORG_CODE-INITIALS-###

    Process:
    1. Normalize prenom/nom to extract clean initials (accents stripped)
    2. Atomically increment counter scoped to (org_code, initials)
    3. Format: f"{org_code}-{initials}-{seq:03d}"

    Args:
        organisme_code: Organization code (e.g., "ISEN", "ESTACA", "SYSADMIN")
        prenom: First name (may contain accents)
        nom: Last name (may contain accents)

    Returns:
        str: Generated matricule (e.g., "ISEN-TM-001", "ESTACA-LG-042")

    Example:
        generate_matricule("ISEN", "Thierry", "Margoulin") -> "ISEN-TM-001"
        generate_matricule("ISEN", "Thierry", "Margoulin") -> "ISEN-TM-002"  # Next TM
        generate_matricule("ESTACA", "Laurent", "Gaubil") -> "ESTACA-LG-001"
    """
    # Step 1: Extract and normalize initials
    initials = normalize_initials(prenom, nom)
    logger.debug(f"Extracted initials: {prenom} {nom} -> {initials}")

    # Step 2: Get next sequence number (atomic increment)
    seq = get_next_matricule_sequence(organisme_code, initials)

    # Step 3: Format matricule
    matricule = f"{organisme_code}-{initials}-{seq:03d}"
    logger.info(f"Generated matricule: {matricule} (org={organisme_code}, initials={initials}, seq={seq})")

    return matricule
