import unittest

from budget_planner.domain.money import Money
from budget_planner.ui.money_text import dollars


class TestDollars(unittest.TestCase):
    def test_shows_a_dollar_sign_and_two_decimals(self):
        self.assertEqual(dollars(Money.from_str("5")), "$5.00")

    def test_has_thousands_separators(self):
        self.assertEqual(dollars(Money.from_str("1234567.5")), "$1,234,567.50")

    def test_zero(self):
        self.assertEqual(dollars(Money.zero()), "$0.00")

    def test_negative_amounts_put_the_minus_sign_before_the_dollar_sign(self):
        self.assertEqual(dollars(Money.from_str("-12")), "-$12.00")


if __name__ == "__main__":
    unittest.main()
