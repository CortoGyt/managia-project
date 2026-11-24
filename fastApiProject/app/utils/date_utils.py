"""
Date utilities for consumption period boundary calculations.

[WARNING] NOT CURRENTLY USED IN PRODUCTION [WARNING]
=====================================

Built for a registration-anchored monthly consumption model (per-user billing
cycle starting on their signup date, with calendar month alignment after Month 1).
However, the project decided to use pure calendar-month periods (1st-to-1st for
all users) instead, for simplicity and consistency with standard billing cycles.

This module is kept here, fully tested, in case registration-anchored billing
is revisited later (e.g., for prorated first-month promos or a 'days since joining'
feature). Do not import this into the current consumption/budget feature.

For the actual pure-calendar-month aggregation currently in use, see:
- obtenir_mois_calendaire_courant()   in utils/calendar_utils.py
- _obtenir_usage_combine() with date filtering   in crud/usage_crud.py

=================================================================

Original registration-anchored model (archived logic, not used):
- Period 1: registration_date to the 1st of the following calendar month (exclusive)
- Periods 2+: pure calendar months, 1st to 1st, forever
"""

from datetime import date


def obtenir_periode_consommation(
    registration_date: date,
    reference_date: date
) -> tuple[date, date]:
    """
    Compute the consumption period boundaries for a given reference date.

    Period semantics:
    - Period 1: starts on registration_date, ends at 1st of following month (exclusive)
    - Periods 2+: pure calendar months, 1st to 1st (exclusive end)

    Args:
        registration_date: User registration date (date object)
        reference_date: Query date to find current period (date object).
                       Must be >= registration_date.

    Returns:
        Tuple[date, date]: (period_start, period_end) where period covers
                           [period_start, period_end)   end is exclusive.
                           The period contains all dates >= period_start and < period_end.

    Raises:
        ValueError: If reference_date < registration_date

    Examples:
        # Registration on Jan 1, 2026; query for Jan 15
        obtenir_periode_consommation(date(2026, 1, 1), date(2026, 1, 15))
        -> (date(2026, 1, 1), date(2026, 2, 1))  # Jan 1 to Feb 1

        # Registration on Jan 31, 2026; query for Jan 31
        obtenir_periode_consommation(date(2026, 1, 31), date(2026, 1, 31))
        -> (date(2026, 1, 31), date(2026, 2, 1))  # Jan 31 to Feb 1 (1 day)

        # Registration on Dec 31, 2026; query for Jan 5, 2027
        obtenir_periode_consommation(date(2026, 12, 31), date(2027, 1, 5))
        -> (date(2027, 1, 1), date(2027, 2, 1))  # Jan 1 to Feb 1, 2027
    """
    # Input validation: reference_date cannot be before registration_date
    if reference_date < registration_date:
        raise ValueError("reference_date cannot be before registration_date")

    # Compute first_period_end: the 1st of the month following registration_date's month
    reg_year = registration_date.year
    reg_month = registration_date.month

    # Month rolls over from 12 to 1 of next year
    if reg_month == 12:
        first_period_end = date(reg_year + 1, 1, 1)
    else:
        first_period_end = date(reg_year, reg_month + 1, 1)

    # If reference_date is in Period 1, return early
    if reference_date < first_period_end:
        return (registration_date, first_period_end)

    # Period 2+ computation   O(1) direct arithmetic (no loop)
    # The period containing reference_date is a pure calendar month starting at the 1st
    current_start = date(reference_date.year, reference_date.month, 1)

    # Period end is always the 1st of the next month
    current_end = _obtenir_borne_du_mois_suivant(current_start)

    return (current_start, current_end)


def _obtenir_borne_du_mois_suivant(d: date) -> date:
    """
    Return the date of the 1st of the next month after date d.

    Helper for computing pure calendar month boundaries.

    Args:
        d: Input date (any day of any month)

    Returns:
        date: The 1st of the following month

    Examples:
        _obtenir_borne_du_mois_suivant(date(2026, 1, 15)) -> date(2026, 2, 1)
        _obtenir_borne_du_mois_suivant(date(2026, 12, 31)) -> date(2027, 1, 1)
    """
    year = d.year
    month = d.month

    if month == 12:
        return date(year + 1, 1, 1)
    else:
        return date(year, month + 1, 1)
