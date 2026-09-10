"""
Calendar utilities for pure calendar-month period calculations.

Used for the current consumption/budget aggregation feature, which uses
standard calendar months (1st-to-1st for all users, simple and consistent).
"""

from datetime import date, datetime, timezone


def get_current_calendar_month(reference_date: date | None = None) -> tuple[date, date]:
    """
    Return the calendar month boundaries for a given reference date.

    Returns the month containing the reference date as [start, end)   start is
    inclusive, end is exclusive. If no reference date is provided, uses today.

    Args:
        reference_date: The date to find the month for (date object).
                       If None, defaults to today. Must be explicit for testability.

    Returns:
        Tuple[date, date]: (first_of_month, first_of_next_month)
                          Represents [first_of_month, first_of_next_month)
                          the entire calendar month containing reference_date.

    Examples:
        # Query for Jan 15, 2026 → Jan 1 to Feb 1
        get_current_calendar_month(date(2026, 1, 15))
        -> (date(2026, 1, 1), date(2026, 2, 1))

        # Query for Dec 25, 2026 → Dec 1 to Jan 1 (year rollover)
        get_current_calendar_month(date(2026, 12, 25))
        -> (date(2026, 12, 1), date(2027, 1, 1))

        # Query for Jan 1, 2026 (month start) → still Jan 1 to Feb 1
        get_current_calendar_month(date(2026, 1, 1))
        -> (date(2026, 1, 1), date(2026, 2, 1))
    """
    if reference_date is None:
        reference_date = datetime.now(timezone.utc).date()

    # First day of the month
    month_start = date(reference_date.year, reference_date.month, 1)

    # First day of the next month (handles Dec → Jan rollover automatically)
    if reference_date.month == 12:
        month_end = date(reference_date.year + 1, 1, 1)
    else:
        month_end = date(reference_date.year, reference_date.month + 1, 1)

    return (month_start, month_end)
