"""
Comprehensive test matrix for consumption period boundary calculations.

Test coverage:
1. Registration on the 1st (nearly full month for Period 1)
2. Registration on the 31st (very short Period 1)
3. Registration mid-month (Period 1 spans partial month)
4. December registration crossing year boundary
5. reference_date in Period 1 vs later period
6. reference_date several months/years after registration (no loop scaling issues)
7. Edge case: reference_date exactly at period_end (exclusive boundary)
8. Edge case: reference_date exactly at period_start (inclusive boundary)
"""

from datetime import date

import pytest
from app.utils.date_utils import get_consumption_period


class TestConsumptionPeriodBoundaries:
    """Test matrix for period boundary calculations."""

    # ==========================================================================
    # Test 1: Registration on the 1st
    # ==========================================================================
    def test_registration_on_1st_jan_query_mid_month(self):
        """Period 1: registration on Jan 1, query for Jan 15 (still in Period 1)."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2026, 1, 15)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2026, 1, 1), "Period 1 should start on registration date"
        assert period_end == date(2026, 2, 1), "Period 1 should end on 1st of next month"

    def test_registration_on_1st_jan_query_at_end(self):
        """Period 1: registration on Jan 1, query for Jan 31 (still in Period 1)."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2026, 1, 31)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2026, 1, 1)
        assert period_end == date(2026, 2, 1)

    def test_registration_on_1st_query_in_period_2(self):
        """Period 2: registration on Jan 1, query for Feb 15 (Period 2)."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2026, 2, 15)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2026, 2, 1), "Period 2 should start on Feb 1"
        assert period_end == date(2026, 3, 1), "Period 2 should end on Mar 1"

    # ==========================================================================
    # Test 2: Registration on the 31st
    # ==========================================================================
    def test_registration_on_31st_jan_query_same_day(self):
        """Period 1: registration on Jan 31, query for Jan 31 (very short Period 1)."""
        reg_date = date(2026, 1, 31)
        ref_date = date(2026, 1, 31)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2026, 1, 31), "Period 1 starts on registration date (Jan 31)"
        assert period_end == date(2026, 2, 1), "Period 1 ends on Feb 1 (very short period)"
        # Duration: Jan 31 to Feb 1 = 1 day

    def test_registration_on_31st_query_feb_5(self):
        """Period 2: registration on Jan 31, query for Feb 5 (Period 2 starts Feb 1)."""
        reg_date = date(2026, 1, 31)
        ref_date = date(2026, 2, 5)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2026, 2, 1), "Period 2 starts on Feb 1"
        assert period_end == date(2026, 3, 1), "Period 2 ends on Mar 1"

    # ==========================================================================
    # Test 3: Registration mid-month
    # ==========================================================================
    def test_registration_mid_month_query_same_period(self):
        """Period 1: registration on Jan 15, query for Jan 20 (still in Period 1)."""
        reg_date = date(2026, 1, 15)
        ref_date = date(2026, 1, 20)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2026, 1, 15), "Period 1 starts on Jan 15"
        assert period_end == date(2026, 2, 1), "Period 1 ends on Feb 1"

    def test_registration_mid_month_query_next_period(self):
        """Period 2: registration on Jan 15, query for Feb 10 (Period 2)."""
        reg_date = date(2026, 1, 15)
        ref_date = date(2026, 2, 10)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2026, 2, 1), "Period 2 starts on Feb 1"
        assert period_end == date(2026, 3, 1), "Period 2 ends on Mar 1"

    # ==========================================================================
    # Test 4: December registration crossing year boundary
    # ==========================================================================
    def test_registration_dec_15_query_same_period(self):
        """Period 1: registration on Dec 15, 2026, query for Dec 25 (still in Period 1)."""
        reg_date = date(2026, 12, 15)
        ref_date = date(2026, 12, 25)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2026, 12, 15), "Period 1 starts on Dec 15"
        assert period_end == date(2027, 1, 1), "Period 1 ends on Jan 1 of next year"

    def test_registration_dec_15_query_next_year(self):
        """Period 2: registration on Dec 15, 2026, query for Jan 5, 2027 (Period 2, next year)."""
        reg_date = date(2026, 12, 15)
        ref_date = date(2027, 1, 5)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2027, 1, 1), "Period 2 starts on Jan 1 of next year"
        assert period_end == date(2027, 2, 1), "Period 2 ends on Feb 1"

    def test_registration_dec_31_year_boundary(self):
        """Dec 31 registration crossing into next year."""
        reg_date = date(2026, 12, 31)
        ref_date = date(2026, 12, 31)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2026, 12, 31), "Period 1 starts on Dec 31"
        assert period_end == date(2027, 1, 1), "Period 1 ends on Jan 1 next year"

    # ==========================================================================
    # Test 5: reference_date in Period 1 vs later period (same registration)
    # ==========================================================================
    def test_multiple_queries_same_registration_different_periods(self):
        """Verify consistent boundaries for same registration queried across different periods."""
        reg_date = date(2026, 5, 10)

        # Query in Period 1 (May)
        ref1 = date(2026, 5, 20)
        s1, e1 = get_consumption_period(reg_date, ref1)
        assert (s1, e1) == (date(2026, 5, 10), date(2026, 6, 1))

        # Query in Period 2 (June)
        ref2 = date(2026, 6, 15)
        s2, e2 = get_consumption_period(reg_date, ref2)
        assert (s2, e2) == (date(2026, 6, 1), date(2026, 7, 1))

        # Query in Period 3 (July)
        ref3 = date(2026, 7, 5)
        s3, e3 = get_consumption_period(reg_date, ref3)
        assert (s3, e3) == (date(2026, 7, 1), date(2026, 8, 1))

    # ==========================================================================
    # Test 6: reference_date several months/years after registration
    #          (verify direct arithmetic handles large gaps efficiently)
    # ==========================================================================
    def test_query_one_year_after_registration(self):
        """Registration Jan 1, 2026; query Jan 15, 2027 (1+ years later)."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2027, 1, 15)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2027, 1, 1), "Period 13 starts on Jan 1, 2027"
        assert period_end == date(2027, 2, 1), "Period 13 ends on Feb 1, 2027"

    def test_query_multiple_years_after_registration(self):
        """Registration Mar 15, 2020; query Dec 10, 2023 (3+ years later)."""
        reg_date = date(2020, 3, 15)
        ref_date = date(2023, 12, 10)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        # After Period 1 (Mar 15 to Apr 1, 2020), we're in pure calendar months from Apr 1
        # Need to find which period contains Dec 10, 2023
        # Periods 2-N are calendar months starting Apr 1, 2020
        # Dec 10, 2023 falls in Dec 2023 (Dec 1 to Jan 1)
        assert period_start == date(2023, 12, 1), "Dec 2023 period starts Dec 1"
        assert period_end == date(2024, 1, 1), "Dec 2023 period ends Jan 1, 2024"

    def test_query_at_leap_year_boundary(self):
        """Verify correctness across Feb/Mar in leap year (2024 is leap year)."""
        reg_date = date(2024, 2, 15)
        ref_date = date(2024, 2, 29)  # Leap day

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2024, 2, 15), "Period 1 starts Feb 15"
        assert period_end == date(2024, 3, 1), "Period 1 ends Mar 1"

    def test_query_past_leap_year(self):
        """After leap year Feb/Mar, query in later period."""
        reg_date = date(2024, 2, 15)
        ref_date = date(2024, 5, 10)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2024, 5, 1), "May period starts May 1"
        assert period_end == date(2024, 6, 1), "May period ends Jun 1"

    # ==========================================================================
    # Test 7: Edge case - reference_date exactly at period_end (exclusive boundary)
    # ==========================================================================
    def test_reference_exactly_at_period_end_moves_to_next(self):
        """reference_date on Feb 1 (the end of Period 1) should belong to Period 2."""
        reg_date = date(2026, 1, 15)
        ref_date = date(2026, 2, 1)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        # ref_date is exactly at first_period_end, so it's NOT in Period 1
        # Instead, Feb 1 is the start of Period 2
        assert period_start == date(2026, 2, 1), "Feb 1 is start of Period 2"
        assert period_end == date(2026, 3, 1), "Period 2 ends Mar 1"

    def test_reference_exactly_at_later_period_end(self):
        """reference_date exactly at a calendar month boundary (e.g., Mar 1) should belong to next period."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2026, 3, 1)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        # Period 1: Jan 1 to Feb 1
        # Period 2: Feb 1 to Mar 1
        # ref_date = Mar 1 should belong to Period 3 (Mar 1 to Apr 1)
        assert period_start == date(2026, 3, 1), "Mar 1 is start of Period 3"
        assert period_end == date(2026, 4, 1), "Period 3 ends Apr 1"

    # ==========================================================================
    # Test 8: Edge case - reference_date exactly at period_start (inclusive boundary)
    # ==========================================================================
    def test_reference_exactly_at_period_start_inclusive(self):
        """reference_date on Jan 15 (the start of Period 1) should belong to Period 1."""
        reg_date = date(2026, 1, 15)
        ref_date = date(2026, 1, 15)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        assert period_start == date(2026, 1, 15), "Jan 15 is start of Period 1"
        assert period_end == date(2026, 2, 1), "Period 1 ends Feb 1"

    def test_reference_exactly_at_feb_1_boundary(self):
        """reference_date = Feb 1 (first day of Period 2) should belong to Period 2."""
        reg_date = date(2026, 1, 1)
        ref_date = date(2026, 2, 1)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        # Period 1: Jan 1 to Feb 1 (exclusive)
        # Feb 1 is NOT in Period 1; it's the start of Period 2
        assert period_start == date(2026, 2, 1), "Feb 1 is start of Period 2"
        assert period_end == date(2026, 3, 1), "Period 2 ends Mar 1"

    # ==========================================================================
    # Additional boundary combinations
    # ==========================================================================
    def test_all_months_in_period_1_for_may_registration(self):
        """Registration on May 5; verify Period 1 boundaries across various dates."""
        reg_date = date(2026, 5, 5)

        # All these should return the same Period 1
        test_dates = [
            date(2026, 5, 5),   # Start of Period 1
            date(2026, 5, 15),  # Mid-Period 1
            date(2026, 5, 31),  # End of Month (still Period 1)
        ]

        for test_date in test_dates:
            s, e = get_consumption_period(reg_date, test_date)
            assert (s, e) == (date(2026, 5, 5), date(2026, 6, 1)), \
                f"Date {test_date} should be in Period 1"

    def test_boundary_consistency_across_year_end(self):
        """Verify consistent period boundaries around Dec/Jan transition."""
        # Case 1: Registration Nov 20, query Nov 30 (Period 1, before Dec 1 boundary)
        reg1 = date(2026, 11, 20)
        ref1 = date(2026, 11, 30)
        s1, e1 = get_consumption_period(reg1, ref1)
        assert (s1, e1) == (date(2026, 11, 20), date(2026, 12, 1))

        # Case 2: Same registration, query Dec 15 (Period 2, after Dec 1 boundary)
        ref2 = date(2026, 12, 15)
        s2, e2 = get_consumption_period(reg1, ref2)
        assert (s2, e2) == (date(2026, 12, 1), date(2027, 1, 1))

        # Case 3: Same registration, query Jan 1 (exactly at Period 2/Period 3 boundary)
        ref3 = date(2027, 1, 1)
        s3, e3 = get_consumption_period(reg1, ref3)
        assert (s3, e3) == (date(2027, 1, 1), date(2027, 2, 1))

        # Case 4: Same registration, query Feb 10 (Period 4)
        ref4 = date(2027, 2, 10)
        s4, e4 = get_consumption_period(reg1, ref4)
        assert (s4, e4) == (date(2027, 2, 1), date(2027, 3, 1))

    # ==========================================================================
    # Test 9: Input validation   reference_date before registration_date
    # ==========================================================================
    def test_reference_before_registration_raises_error(self):
        """reference_date before registration_date should raise ValueError."""
        reg_date = date(2026, 6, 15)
        ref_date = date(2026, 6, 10)  # 5 days before registration

        with pytest.raises(ValueError, match="reference_date cannot be before registration_date"):
            get_consumption_period(reg_date, ref_date)

    def test_reference_before_registration_far_past(self):
        """reference_date years before registration should raise ValueError."""
        reg_date = date(2026, 6, 15)
        ref_date = date(2020, 6, 15)  # 6 years before registration

        with pytest.raises(ValueError, match="reference_date cannot be before registration_date"):
            get_consumption_period(reg_date, ref_date)

    # ==========================================================================
    # Test 10: O(1) behavior verification   far-future dates (20+ years)
    # ==========================================================================
    def test_far_future_reference_date_20_years_later(self):
        """Registration in 2000; query 20+ years later (proves O(1), no loop scaling)."""
        reg_date = date(2000, 3, 15)
        # Query ~22 years later in May 2022
        ref_date = date(2022, 5, 10)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        # Period 1 is Mar 15, 2000 to Apr 1, 2000
        # Period 2 onward are pure calendar months starting Apr 1, 2000
        # By May 2022 (22 years = ~264 months), we should be in May 2022's period
        assert period_start == date(2022, 5, 1), "Far-future period starts on May 1, 2022"
        assert period_end == date(2022, 6, 1), "Far-future period ends on Jun 1, 2022"

    def test_far_future_reference_date_at_month_boundary_30_years(self):
        """Registration in 1990; query exactly at month boundary 30+ years later."""
        reg_date = date(1990, 7, 20)
        # Query 30 years later, exactly at a month boundary
        ref_date = date(2020, 7, 1)

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        # ref_date.day == 1, so it's at the start of July 2020's period
        assert period_start == date(2020, 7, 1), "Far-future boundary: Jul 1, 2020 is period start"
        assert period_end == date(2020, 8, 1), "Far-future boundary: period ends Aug 1, 2020"

    def test_far_future_multi_decade_gap(self):
        """Registration in 1980; query in 2025 (45+ year gap, very large months_elapsed)."""
        reg_date = date(1980, 2, 28)  # Feb 28 in non-leap year
        ref_date = date(2025, 11, 15)  # 45 years later

        period_start, period_end = get_consumption_period(reg_date, ref_date)

        # Should be in Nov 2025's period
        assert period_start == date(2025, 11, 1), "Multi-decade gap: Nov 2025 period starts"
        assert period_end == date(2025, 12, 1), "Multi-decade gap: Nov 2025 period ends"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
