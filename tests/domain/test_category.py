import unittest

from budget_planner.domain.category import (
    CategoryCount,
    category_counts,
    ensure_category_is_free,
    move_expenses,
    same_category,
)
from tests.helpers import _create_expense


class TestCategoryCounts(unittest.TestCase):
    def test_counts_each_category_sorted_by_name_ignoring_case(self):
        expenses = [
            _create_expense(category="utility"), _create_expense(category="Health"),
            _create_expense(category="utility"),
        ]

        self.assertEqual(
            category_counts(expenses, []),
            [CategoryCount("Health", 1), CategoryCount("utility", 2)],
        )

    def test_names_that_differ_only_in_case_are_one_category(self):
        expenses = [_create_expense(category="Utility"), _create_expense(category="utility")]

        self.assertEqual(category_counts(expenses, []), [CategoryCount("Utility", 2)])

    def test_a_category_added_on_its_own_is_listed_with_no_expenses(self):
        self.assertEqual(category_counts([], ["Pets"]), [CategoryCount("Pets", 0)])

    def test_an_added_name_sets_the_spelling(self):
        expenses = [_create_expense(category="pets")]

        self.assertEqual(category_counts(expenses, ["Pets"]), [CategoryCount("Pets", 1)])


class TestEnsureCategoryIsFree(unittest.TestCase):
    def test_a_blank_name_is_refused(self):
        with self.assertRaises(ValueError):
            ensure_category_is_free("  ", [])

    def test_an_existing_name_is_refused_in_any_case(self):
        with self.assertRaises(ValueError):
            ensure_category_is_free("health", ["Health"])

    def test_a_new_name_is_fine(self):
        ensure_category_is_free("Pets", ["Health"])


class TestMoveExpenses(unittest.TestCase):
    def test_only_the_expenses_in_that_category_change(self):
        a, b = _create_expense(category="Old"), _create_expense(category="Other")

        result = move_expenses([a, b], "old", "New")

        self.assertEqual([e.category for e in result], ["New", "Other"])
        self.assertEqual([e.id for e in result], [a.id, b.id])

    def test_same_category_ignores_case_and_padding(self):
        self.assertTrue(same_category(" Utility", "utility "))


if __name__ == "__main__":
    unittest.main()
