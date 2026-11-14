import unittest
from datetime import date
from decimal import Decimal

from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.money import Money
from budget_planner.domain.summary import summarize_by_category

from tests.helpers import _create_expense


def _occurrence(category: str, amount: str) -> ExpenseOccurrence:
    expense = _create_expense(category=category, amount=Money.from_str(amount))
    return ExpenseOccurrence(expense=expense, due_date=date(2026, 11, 1))


def _by_name(summary):
    return {item.category: item for item in summary.categories}


class TestTotals(unittest.TestCase):
    def test_no_occurrences_gives_no_categories_and_a_zero_total(self):
        summary = summarize_by_category([])

        self.assertEqual(summary.categories, [])
        self.assertEqual(summary.grand_total, Money.zero())

    def test_each_category_is_the_sum_of_its_occurrences(self):
        summary = summarize_by_category([
            _occurrence("utility", "35.00"),
            _occurrence("utility", "10.50"),
            _occurrence("health", "50.00"),
        ])

        totals = _by_name(summary)
        self.assertEqual(totals["utility"].total, Money.from_str("45.50"))
        self.assertEqual(totals["health"].total, Money.from_str("50.00"))

    def test_the_grand_total_covers_every_category(self):
        summary = summarize_by_category([
            _occurrence("utility", "35.00"), _occurrence("health", "50.00"),
        ])

        self.assertEqual(summary.grand_total, Money.from_str("85.00"))

    def test_totals_are_exact_to_the_cent(self):
        summary = summarize_by_category([
            _occurrence("a", "0.10"), _occurrence("a", "0.20"),
        ])

        self.assertEqual(summary.grand_total, Money.from_str("0.30"))

    def test_categories_that_differ_only_by_case_stay_separate(self):
        summary = summarize_by_category([
            _occurrence("Utility", "1.00"), _occurrence("utility", "1.00"),
        ])

        self.assertEqual(len(summary.categories), 2)


class TestShares(unittest.TestCase):
    def test_share_is_the_percent_of_the_grand_total_to_one_decimal(self):
        summary = summarize_by_category([
            _occurrence("health", "50.00"),
            _occurrence("utility", "35.00"),
            _occurrence("fitness", "29.99"),
        ])

        shares = {name: item.share for name, item in _by_name(summary).items()}
        self.assertEqual(shares, {
            "health": Decimal("43.5"),
            "utility": Decimal("30.4"),
            "fitness": Decimal("26.1"),
        })

    def test_a_single_category_is_one_hundred_percent(self):
        summary = summarize_by_category([_occurrence("health", "50.00")])

        self.assertEqual(summary.categories[0].share, Decimal("100.0"))

    def test_rounded_shares_can_fall_a_hair_short_of_one_hundred(self):
        summary = summarize_by_category([
            _occurrence("a", "10.00"), _occurrence("b", "10.00"),
            _occurrence("c", "10.00"),
        ])

        self.assertEqual({i.share for i in summary.categories}, {Decimal("33.3")})

    def test_halves_round_up(self):
        summary = summarize_by_category([
            _occurrence("a", "1.00"), _occurrence("b", "15.00"),
            _occurrence("c", "984.00"),
        ])

        self.assertEqual(_by_name(summary)["a"].share, Decimal("0.1"))

    def test_a_grand_total_of_zero_gives_zero_shares_without_dividing(self):
        summary = summarize_by_category([_occurrence("a", "0.00")])

        self.assertEqual(summary.categories[0].share, Decimal("0.0"))


class TestOrder(unittest.TestCase):
    def test_biggest_category_comes_first(self):
        summary = summarize_by_category([
            _occurrence("small", "5.00"), _occurrence("big", "500.00"),
            _occurrence("medium", "50.00"),
        ])

        self.assertEqual(
            [item.category for item in summary.categories],
            ["big", "medium", "small"],
        )

    def test_ties_are_sorted_alphabetically(self):
        summary = summarize_by_category([
            _occurrence("zebra", "5.00"), _occurrence("apple", "5.00"),
        ])

        self.assertEqual(
            [item.category for item in summary.categories], ["apple", "zebra"]
        )


if __name__ == "__main__":
    unittest.main()
