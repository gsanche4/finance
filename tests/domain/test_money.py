import unittest
from dataclasses import FrozenInstanceError
from decimal import Decimal

from budget_planner.domain.money import Money


class TestFromStr(unittest.TestCase):
    def test_whole_number_is_held_to_two_places(self):
        self.assertEqual(Money.from_str("5").amount, Decimal("5.00"))

    def test_surrounding_whitespace_is_ignored(self):
        self.assertEqual(Money.from_str("  5.99 "), Money.from_str("5.99"))

    def test_same_value_written_differently_is_equal(self):
        self.assertEqual(Money.from_str("5.0"), Money.from_str("5.00"))

    def test_more_than_two_decimal_places_is_rejected(self):
        with self.assertRaises(ValueError):
            Money.from_str("1.999")

    def test_text_that_is_not_a_number_is_rejected(self):
        for text in ["abc", "", "NaN", "Infinity"]:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    Money.from_str(text)


class TestConstruction(unittest.TestCase):
    def test_float_is_rejected(self):
        with self.assertRaises(TypeError):
            Money(5.99)

    def test_is_immutable(self):
        money = Money.from_str("5.99")
        with self.assertRaises(FrozenInstanceError):
            money.amount = Decimal("1.00")


class TestArithmetic(unittest.TestCase):
    def test_addition_is_exact(self):
        total = Money.from_str("0.10") + Money.from_str("0.20")

        self.assertEqual(total, Money.from_str("0.30"))

    def test_sum_works_when_starting_from_zero(self):
        amounts = [Money.from_str("1.10"), Money.from_str("2.20")]

        self.assertEqual(sum(amounts, Money.zero()), Money.from_str("3.30"))

    def test_adding_a_plain_number_is_rejected(self):
        with self.assertRaises(TypeError):
            Money.from_str("1.00") + 1


class TestOrdering(unittest.TestCase):
    def test_smaller_amount_sorts_before_larger(self):
        self.assertLess(Money.from_str("1.00"), Money.from_str("1.01"))


class TestFormatting(unittest.TestCase):
    def test_str_has_thousands_separator_and_two_places(self):
        self.assertEqual(str(Money.from_str("1234.5")), "1,234.50")

    def test_format_spec_is_applied(self):
        self.assertEqual(f"{Money.from_str('1234.5'):,.2f}", "1,234.50")

    def test_plain_format_has_no_thousands_separator(self):
        self.assertEqual(format(Money.from_str("1234.5"), "f"), "1234.50")


class TestSubtraction(unittest.TestCase):
    def test_subtracts_exactly(self):
        self.assertEqual(
            Money.from_str("0.30") - Money.from_str("0.10"), Money.from_str("0.20")
        )

    def test_the_result_can_be_negative(self):
        self.assertEqual(
            Money.from_str("1.00") - Money.from_str("2.50"), Money.from_str("-1.50")
        )

    def test_subtracting_a_plain_number_is_rejected(self):
        with self.assertRaises(TypeError):
            Money.from_str("1.00") - 1
