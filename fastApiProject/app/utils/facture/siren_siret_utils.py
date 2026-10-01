"""Validation des numéros SIREN et SIRET."""


def _luhn_valide(chiffres: str) -> bool:
    """Vérifie la clé de Luhn : on double un chiffre sur deux en partant de la droite
    (le dernier chiffre n'est pas doublé)."""
    somme = 0
    position_depuis_droite = 0
    for caractere in reversed(chiffres):
        chiffre = int(caractere)
        if position_depuis_droite % 2 == 1:
            chiffre *= 2
            if chiffre > 9:
                chiffre -= 9
        somme += chiffre
        position_depuis_droite += 1
    return somme % 10 == 0


def siren_valide(siren: str) -> bool:
    """Un SIREN a 9 chiffres et respecte la clé de Luhn."""
    if not isinstance(siren, str):
        return False
    if len(siren) != 9 or not siren.isdigit():
        return False
    return _luhn_valide(siren)


def siret_valide(siret: str) -> bool:
    """Un SIRET a 14 chiffres et respecte la clé de Luhn.

    Limite connue : les SIRET de La Poste (SIREN 356000000) suivent une règle
    de contrôle différente. Pour ce préfixe on ne vérifie que le format.
    """
    if not isinstance(siret, str):
        return False
    if len(siret) != 14 or not siret.isdigit():
        return False
    if siret.startswith("356000000"):
        return True
    return _luhn_valide(siret)
