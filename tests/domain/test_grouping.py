import unittest
from datetime import date

from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.grouping import group_by

from tests.helpers import _create_expense


def _occurrence(merchant: str, category: str) -> ExpenseOccurrence:
    expense = _create_expense(merchant=merchant, category=category)
    return ExpenseOccurrence(expense=expense, due_date=date(2026, 10, 21))


def _category(occurrence: ExpenseOccurrence) -> str:
    return occurrence.expense.category


class TestGroupBy(unittest.TestCase):
    def test_empty_input_returns_empty_dict(self):
        self.assertEqual(group_by([], key=_category), {})

    def test_occurrences_are_grouped_by_the_key(self):
        a = _occurrence("A", "utility")
        b = _occurrence("B", "health")
        c = _occurrence("C", "utility")

        groups = group_by([a, b, c], key=_category)

        self.assertEqual(groups, {"health": [b], "utility": [a, c]})

    def test_groups_are_in_alphabetical_order(self):
        occurrences = [
            _occurrence("A", "utility"),
            _occurrence("B", "health"),
            _occurrence("C", "obligation"),
        ]

        groups = group_by(occurrences, key=_category)

        self.assertEqual(list(groups), ["health", "obligation", "utility"])

    def test_each_group_keeps_the_input_order(self):
        first = _occurrence("First", "utility")
        second = _occurrence("Second", "utility")

        groups = group_by([second, first], key=_category)

        self.assertEqual(groups["utility"], [second, first])

    def test_categories_that_differ_only_by_case_are_separate_groups(self):
        occurrences = [_occurrence("A", "Utility"), _occurrence("B", "utility")]

        groups = group_by(occurrences, key=_category)

        self.assertEqual(len(groups), 2)
