import unittest
from datetime import date
from decimal import Decimal

from budget_planner.domain.money import Money
from budget_planner.web.formatting import (
    FILTERS,
    dollars,
    long_date,
    month_year,
    percent,
    titled,
    short_date,
)


class TestFormatting(unittest.TestCase):
    def test_dollars_has_a_sign_separators_and_cents(self):
        self.assertEqual(dollars(Money.from_str("1234.5")), "$1,234.50")

    def test_negative_dollars_put_the_minus_before_the_sign(self):
        self.assertEqual(dollars(Money.from_str("-12")), "-$12.00")

    def test_zero(self):
        self.assertEqual(dollars(Money.zero()), "$0.00")

    def test_short_date(self):
        self.assertEqual(short_date(date(2026, 11, 7)), "11/07/26")

    def test_long_date_has_no_leading_zero_on_the_day(self):
        self.assertEqual(long_date(date(2026, 11, 3)), "Tuesday, November 3, 2026")

    def test_month_year(self):
        self.assertEqual(month_year(date(2026, 11, 1)), "November 2026")

    def test_percent_has_one_decimal(self):
        self.assertEqual(percent(Decimal("36.8")), "36.8%")
        self.assertEqual(percent(Decimal("100")), "100.0%")

    def test_titled_capitalizes_each_lowercase_word(self):
        self.assertEqual(titled("student loan"), "Student Loan")
        self.assertEqual(titled("utility"), "Utility")

    def test_titled_leaves_words_that_already_have_capitals_alone(self):
        self.assertEqual(titled("NJCLASS loan"), "NJCLASS Loan")
        self.assertEqual(titled("iPhone plan"), "iPhone Plan")

    def test_titled_does_not_capitalize_after_an_apostrophe(self):
        self.assertEqual(titled("don't pay"), "Don't Pay")

    def test_titled_handles_brackets_and_blank(self):
        self.assertEqual(titled("(no card)"), "(No Card)")
        self.assertEqual(titled(""), "")

    def test_every_helper_is_available_to_the_templates(self):
        self.assertEqual(
            set(FILTERS), {"dollars", "short_date", "long_date", "month_year", "percent", "titled", "period", "clock", "hours"}
        )


if __name__ == "__main__":
    unittest.main()


class TestPeriodLabel(unittest.TestCase):
    def test_a_whole_calendar_month_is_named(self):
        from datetime import date
        from budget_planner.domain.date_range import DateRange
        from budget_planner.web.formatting import period
        self.assertEqual("November 2026", period(DateRange.month(2026, 11)))

    def test_other_ranges_show_the_last_day_inside_not_the_excluded_end(self):
        from datetime import date
        from budget_planner.domain.date_range import DateRange
        from budget_planner.web.formatting import period
        self.assertEqual(
            "11/10/26 to 11/23/26", period(DateRange(date(2026, 11, 10), date(2026, 11, 24)))
        )
