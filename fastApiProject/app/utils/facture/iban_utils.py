"""Validation des IBAN (norme ISO 13616, contrôle modulo 97)."""

LONGUEUR_IBAN_FR = 27


def normaliser_iban(iban: str) -> str:
    """Retire tous les espaces et passe en majuscules : 'fr76 3000 ...' -> 'FR763000...'."""
    return "".join(iban.split()).upper()


def iban_valide(iban: str) -> bool:
    if not isinstance(iban, str):
        return False

    iban = normaliser_iban(iban)

    if not iban.isascii() or not iban.isalnum():
        return False
    if len(iban) < 15 or len(iban) > 34:
        return False
    if not iban[:2].isalpha() or not iban[2:4].isdigit():
        return False
    if iban.startswith("FR") and len(iban) != LONGUEUR_IBAN_FR:
        return False

    # On déplace les 4 premiers caractères à la fin, puis on remplace chaque lettre
    # par son rang (A=10 ... Z=35). Le nombre obtenu doit valoir 1 modulo 97.
    reordonne = iban[4:] + iban[:4]
    nombre = ""
    for caractere in reordonne:
        if caractere.isdigit():
            nombre += caractere
        else:
            nombre += str(ord(caractere) - 55)
    return int(nombre) % 97 == 1
