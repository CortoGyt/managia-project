"""
Unit tests for calendar_utils.py   pure calendar month boundary calculations.
"""

from datetime import date

import pytest
from app.utils.calendar_utils import get_current_calendar_month


class TestCalendarMonthBoundaries:
    """Test suite for get_current_calendar_month()."""

    def test_mid_month_date_returns_month_boundaries(self):
        """Mid-month date should return 1st of that month to 1st of next month."""
        ref_date = date(2026, 3, 15)
        start, end = get_current_calendar_month(ref_date)
        assert start == date(2026, 3, 1)
        assert end == date(2026, 4, 1)

    def test_start_of_month_date(self):
        """Date on 1st of month should return same month boundaries."""
        ref_date = date(2026, 5, 1)
        start, end = get_current_calendar_month(ref_date)
        assert start == date(2026, 5, 1)
        assert end == date(2026, 6, 1)

    def test_end_of_month_date(self):
        """Date on last day of month should return that month's boundaries."""
        ref_date = date(2026, 3, 31)  # March has 31 days
        start, end = get_current_calendar_month(ref_date)
        assert start == date(2026, 3, 1)
        assert end == date(2026, 4, 1)

    def test_december_year_rollover(self):
        """December date should roll over to January of next year."""
        ref_date = date(2026, 12, 25)
        start, end = get_current_calendar_month(ref_date)
        assert start == date(2026, 12, 1)
        assert end == date(2027, 1, 1)

    def test_december_1st(self):
        """December 1st should return Dec 1 to Jan 1."""
        ref_date = date(2026, 12, 1)
        start, end = get_current_calendar_month(ref_date)
        assert start == date(2026, 12, 1)
        assert end == date(2027, 1, 1)

    def test_february_leap_year(self):
        """February in leap year should return correct boundaries."""
        # 2024 is a leap year
        ref_date = date(2024, 2, 15)
        start, end = get_current_calendar_month(ref_date)
        assert start == date(2024, 2, 1)
        assert end == date(2024, 3, 1)

    def test_february_non_leap_year(self):
        """February in non-leap year should return correct boundaries."""
        # 2023 is not a leap year
        ref_date = date(2023, 2, 15)
        start, end = get_current_calendar_month(ref_date)
        assert start == date(2023, 2, 1)
        assert end == date(2023, 3, 1)

    def test_default_to_today_when_no_reference_date(self):
        """When no reference_date provided, should use today's date."""
        # This test just confirms it doesn't raise an error and returns valid boundaries
        start, end = get_current_calendar_month()
        # start should be 1st of current month, end should be 1st of next month
        today = date.today()
        expected_start = date(today.year, today.month, 1)
        if today.month == 12:
            expected_end = date(today.year + 1, 1, 1)
        else:
            expected_end = date(today.year, today.month + 1, 1)
        assert start == expected_start
        assert end == expected_end

    def test_all_12_months(self):
        """Verify month boundaries for all 12 months of a year."""
        year = 2026
        expected_ends = [
            date(2026, 2, 1), date(2026, 3, 1), date(2026, 4, 1),
            date(2026, 5, 1), date(2026, 6, 1), date(2026, 7, 1),
            date(2026, 8, 1), date(2026, 9, 1), date(2026, 10, 1),
            date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)
        ]
        for month in range(1, 13):
            ref_date = date(year, month, 15)
            start, end = get_current_calendar_month(ref_date)
            assert start == date(year, month, 1)
            assert end == expected_ends[month - 1]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
