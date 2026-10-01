"""Numérotation légale des factures et des avoirs : format et analyse des numéros.

Format : <préfixe>-<année>-<séquence sur 3 chiffres minimum>, par exemple F-2026-001.
Les séquences sont continues et indépendantes par type de document et par année.
Au-delà de 999, la séquence s'écrit simplement avec plus de chiffres (F-2026-1000).
"""

PREFIXES_PAR_TYPE = {"facture": "F", "avoir": "A"}
ANNEE_MIN = 2000
ANNEE_MAX = 2999


def _verifier_type(type_document: str) -> None:
    if type_document not in PREFIXES_PAR_TYPE:
        raise ValueError(f"Type de document inconnu : {type_document}")


def _verifier_annee(annee: int) -> None:
    if not isinstance(annee, int) or isinstance(annee, bool):
        raise ValueError("L'année doit être un entier")
    if annee < ANNEE_MIN or annee > ANNEE_MAX:
        raise ValueError(f"L'année doit être comprise entre {ANNEE_MIN} et {ANNEE_MAX}")


def cle_compteur(type_document: str, annee: int) -> str:
    """Clé du compteur en base : 'facture-2026', 'avoir-2026'."""
    _verifier_type(type_document)
    _verifier_annee(annee)
    return f"{type_document}-{annee}"


def formater_numero(type_document: str, annee: int, sequence: int) -> str:
    """Construit le numéro : formater_numero('facture', 2026, 1) -> 'F-2026-001'."""
    _verifier_type(type_document)
    _verifier_annee(annee)
    if not isinstance(sequence, int) or isinstance(sequence, bool) or sequence < 1:
        raise ValueError("La séquence doit être un entier supérieur ou égal à 1")
    prefixe = PREFIXES_PAR_TYPE[type_document]
    return f"{prefixe}-{annee}-{sequence:03d}"


def analyser_numero(numero: str) -> tuple:
    """Décompose un numéro en (type_document, annee, sequence), ou lève ValueError.

    Sert notamment à aligner un compteur sur des numéros déjà existants.
    """
    if not isinstance(numero, str):
        raise ValueError("Le numéro doit être une chaîne")

    morceaux = numero.split("-")
    if len(morceaux) != 3:
        raise ValueError(f"Numéro invalide : {numero}")
    prefixe, annee_texte, sequence_texte = morceaux

    type_trouve = None
    for type_candidat, prefixe_candidat in PREFIXES_PAR_TYPE.items():
        if prefixe_candidat == prefixe:
            type_trouve = type_candidat
    if type_trouve is None:
        raise ValueError(f"Préfixe de numéro inconnu : {numero}")

    if len(annee_texte) != 4 or not annee_texte.isascii() or not annee_texte.isdigit():
        raise ValueError(f"Année invalide dans le numéro : {numero}")
    if len(sequence_texte) < 3 or not sequence_texte.isascii() or not sequence_texte.isdigit():
        raise ValueError(f"Séquence invalide dans le numéro : {numero}")

    annee = int(annee_texte)
    sequence = int(sequence_texte)
    _verifier_annee(annee)
    if sequence < 1:
        raise ValueError(f"Séquence invalide dans le numéro : {numero}")
    return type_trouve, annee, sequence
