"""
Validateurs et utilitaires pour l'input validation.
"""

import re
from typing import Optional
from app.core.constants import EMAIL_REGEX, PASSWORD_MIN_LENGTH, PASSWORD_MAX_LENGTH


def validate_email(email: str) -> bool:
    """
    Valide une adresse email selon une regex.

    Args:
        email: L'adresse email à valider

    Returns:
        True si valide, False sinon
    """
    if not email or not isinstance(email, str):
        return False

    email_stripped = email.strip().lower()
    return bool(re.match(EMAIL_REGEX, email_stripped))


def validate_password(password: str) -> tuple[bool, Optional[str]]:
    """
    Valide un mot de passe selon les critères de sécurité.

    Args:
        password: Le mot de passe à valider

    Returns:
        Tuple (is_valid, error_message)
    """
    if not password:
        return False, "Le mot de passe est requis"

    if len(password) < PASSWORD_MIN_LENGTH:
        return False, f"Le mot de passe doit contenir au moins {PASSWORD_MIN_LENGTH} caractères"

    if len(password) > PASSWORD_MAX_LENGTH:
        return False, f"Le mot de passe ne doit pas dépasser {PASSWORD_MAX_LENGTH} caractères"

    # Check for at least one uppercase, lowercase, digit
    has_upper = False
    for c in password:
        if c.isupper():
            has_upper = True
            break
    if not has_upper:
        return False, "Le mot de passe doit contenir au moins une lettre majuscule"

    has_lower = False
    for c in password:
        if c.islower():
            has_lower = True
            break
    if not has_lower:
        return False, "Le mot de passe doit contenir au moins une lettre minuscule"

    has_digit = False
    for c in password:
        if c.isdigit():
            has_digit = True
            break
    if not has_digit:
        return False, "Le mot de passe doit contenir au moins un chiffre"

    return True, None


def sanitize_string(value: str, max_length: int = 255) -> str:
    """
    Nettoie une chaîne de caractères (trim, limit length).

    Args:
        value: La chaîne à nettoyer
        max_length: Longueur maximale

    Returns:
        La chaîne nettoyée
    """
    if not isinstance(value, str):
        return ""
    return value.strip()[:max_length]


def validate_file_type(filename: str, allowed_types: list[str]) -> bool:
    """
    Valide le type de fichier par extension.

    Args:
        filename: Nom du fichier
        allowed_types: List of allowed MIME types or extensions

    Returns:
        True si le type est autorisé
    """
    if not filename:
        return False

    # Get file extension
    file_ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ""

    for allowed in allowed_types:
        # Check by extension
        if allowed.startswith('.') and file_ext == allowed[1:]:
            return True
        # Check by MIME type (basic check)
        if allowed in filename or filename.endswith(allowed.split('/')[-1]):
            return True

    return False
