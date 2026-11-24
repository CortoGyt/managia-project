"""
Validateurs et utilitaires pour l'input validation.
"""

import re

from app.core.constants import EMAIL_REGEX, PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH


def valider_email(email: str) -> bool:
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


def valider_mot_de_passe(password: str) -> tuple[bool, str | None]:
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

    # Vérifie la présence d'au moins une majuscule, une minuscule et un chiffre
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
