import unittest
from datetime import date

from budget_planner.domain.date_range import DateRange
from budget_planner.ui.month_input import parse_month, parse_months_ahead

TODAY = date(2026, 11, 13)


class TestParseMonth(unittest.TestCase):
    def test_blank_means_the_month_that_today_is_in(self):
        self.assertEqual(parse_month("", TODAY), DateRange.month(2026, 11))

    def test_whitespace_only_also_means_this_month(self):
        self.assertEqual(parse_month("   ", TODAY), DateRange.month(2026, 11))

    def test_year_and_month(self):
        self.assertEqual(parse_month("2027-02", TODAY), DateRange.month(2027, 2))

    def test_a_single_digit_month_is_accepted(self):
        self.assertEqual(parse_month("2027-2", TODAY), DateRange.month(2027, 2))

    def test_surrounding_whitespace_is_ignored(self):
        self.assertEqual(parse_month(" 2026-11 ", TODAY), DateRange.month(2026, 11))

    def test_text_that_is_not_a_month_is_rejected_with_a_hint(self):
        for text in ["abc", "11/2026", "2026-11-05", "26-11", "2026/11", "2026-"]:
            with self.subTest(text=text):
                with self.assertRaises(ValueError) as context:
                    parse_month(text, TODAY)
                self.assertIn("2026-11", str(context.exception))

    def test_a_month_number_out_of_range_is_rejected(self):
        for text in ["2026-00", "2026-13"]:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_month(text, TODAY)


class TestParseMonthsAhead(unittest.TestCase):
    def test_blank_means_three_months(self):
        self.assertEqual(parse_months_ahead(""), 3)
        self.assertEqual(parse_months_ahead("   "), 3)

    def test_a_whole_number_of_months(self):
        self.assertEqual(parse_months_ahead("6"), 6)
        self.assertEqual(parse_months_ahead(" 12 "), 12)

    def test_the_limits_are_one_and_sixty(self):
        self.assertEqual(parse_months_ahead("1"), 1)
        self.assertEqual(parse_months_ahead("60"), 60)

    def test_out_of_range_numbers_are_rejected(self):
        for text in ["0", "61", "1000"]:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_months_ahead(text)

    def test_text_that_is_not_a_whole_number_is_rejected_with_a_hint(self):
        for text in ["abc", "-1", "2.5", "3 months"]:
            with self.subTest(text=text):
                with self.assertRaises(ValueError) as context:
                    parse_months_ahead(text)
                self.assertIn("whole number", str(context.exception))


if __name__ == "__main__":
    unittest.main()
