"""
Utilitaire de calendrier pour les calculs de périodes de mois calendaires purs.

Utilisé pour la fonctionnalité d'agrégation de consommation/budget actuelle, qui utilise
des mois calendaires standard (du 1er au 1er pour tous les utilisateurs, simple et cohérent).
"""

from datetime import date, datetime, timezone


def obtenir_mois_calendaire_courant(reference_date: date | None = None) -> tuple[date, date]:
    """
    Renvoie les limites du mois calendaire pour une date de référence donnée.

    Renvoie le mois contenant la date de référence sous la forme [début, fin)   début inclus,
    fin exclusive. Si aucune date de référence n'est fournie, utilise aujourd'hui.

    Args:
        reference_date: La date pour laquelle trouver le mois (objet date).
                       Si None, utilise aujourd'hui par défaut. Doit être explicite pour la testabilité.

    Returns:
        Tuple[date, date]: (premier_du_mois, premier_du_mois_suivant)
                          Représente [premier_du_mois, premier_du_mois_suivant)
                          le mois calendaire entier contenant la date de référence.

    Exemples:
        # Requête pour le 15 janvier 2026 → 1er janvier au 1er février
        obtenir_mois_calendaire_courant(date(2026, 1, 15))
        -> (date(2026, 1, 1), date(2026, 2, 1))

        # Requête pour le 25 décembre 2026 → 1er décembre au 1er janvier (changement d'année)
        obtenir_mois_calendaire_courant(date(2026, 12, 25))
        -> (date(2026, 12, 1), date(2027, 1, 1))

        # Requête pour le 1er janvier 2026 (début du mois) → toujours du 1er janvier au 1er février
        obtenir_mois_calendaire_courant(date(2026, 1, 1))
        -> (date(2026, 1, 1), date(2026, 2, 1))
    """
    if reference_date is None:
        reference_date = datetime.now(timezone.utc).date()

    # Premier jour du mois
    month_start = date(reference_date.year, reference_date.month, 1)

    # Premier jour du mois suivant (gère automatiquement le passage de décembre à janvier)
    if reference_date.month == 12:
        month_end = date(reference_date.year + 1, 1, 1)
    else:
        month_end = date(reference_date.year, reference_date.month + 1, 1)

    return (month_start, month_end)
