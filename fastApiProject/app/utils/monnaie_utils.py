"""Conversions monétaires du registre de consommation, uniquement en entiers.

Unités :
- coût fournisseur : micro-dollars (1 USD = 1 000 000) ;
- taux USD vers EUR : micro-euros par dollar (0,92 EUR/USD = 920 000) ;
- marge : points de base (1 % = 100) ;
- montants en euros : micro-euros (1 EUR = 1 000 000) pour les calculs, centimes pour les plafonds et les factures.

Aucun flottant : les sommes restent exactes. L'arrondi au centime n'a lieu qu'à la facturation.
"""

MICROS_PAR_UNITE = 1_000_000
POINTS_DE_BASE_PAR_UNITE = 10_000
MICRO_EUROS_PAR_CENTIME = 10_000


def prix_en_micro_euros(cout_usd_micros: int, taux_usd_eur_micros: int, marge_bp: int) -> int:
    """Prix facturé au client en micro-euros : coût en dollars converti puis majoré de la marge.

    Le résultat est tronqué à l'unité de micro-euro (une erreur inférieure à un millionième d'euro par ligne).
    """
    numerateur = cout_usd_micros * taux_usd_eur_micros * (POINTS_DE_BASE_PAR_UNITE + marge_bp)
    return numerateur // (MICROS_PAR_UNITE * POINTS_DE_BASE_PAR_UNITE)


def centimes_vers_micro_euros(centimes: int) -> int:
    return centimes * MICRO_EUROS_PAR_CENTIME


def micro_euros_vers_centimes(micro_euros: int) -> int:
    """Arrondi au centime le plus proche (à utiliser seulement pour l'affichage et la facturation)."""
    return (micro_euros + MICRO_EUROS_PAR_CENTIME // 2) // MICRO_EUROS_PAR_CENTIME
