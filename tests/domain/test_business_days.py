import unittest
from datetime import date

from budget_planner.domain.business_days import (
    business_day_on_or_before,
    federal_reserve_holidays,
    is_business_day,
)


class TestFederalReserveHolidays(unittest.TestCase):
    def test_the_holidays_of_2026(self):
        self.assertEqual(sorted(federal_reserve_holidays(2026)), [
            date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 5, 25),
            date(2026, 6, 19), date(2026, 9, 7), date(2026, 10, 12), date(2026, 11, 11),
            date(2026, 11, 26), date(2026, 12, 25),
        ])      # July 4th is a Saturday that year, so banks are open the Friday before

    def test_a_holiday_on_a_sunday_is_observed_on_monday(self):
        self.assertIn(date(2027, 7, 5), federal_reserve_holidays(2027))

    def test_a_holiday_on_a_saturday_is_not_moved(self):
        self.assertTrue(is_business_day(date(2027, 12, 31)))      # New Year's 2028 is a Saturday


class TestBusinessDayOnOrBefore(unittest.TestCase):
    def test_a_business_day_stays(self):
        self.assertEqual(business_day_on_or_before(date(2027, 1, 15)), date(2027, 1, 15))

    def test_a_weekend_moves_back_to_friday(self):
        self.assertEqual(business_day_on_or_before(date(2027, 1, 31)), date(2027, 1, 29))

    def test_a_holiday_monday_moves_back_over_the_weekend(self):
        self.assertEqual(business_day_on_or_before(date(2027, 2, 15)), date(2027, 2, 12))

    def test_new_years_day_moves_into_the_year_before(self):
        self.assertEqual(business_day_on_or_before(date(2027, 1, 1)), date(2026, 12, 31))
