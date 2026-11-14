import unittest
from datetime import date

from budget_planner.domain.schedule import (
    first_occurrence_on_or_after,
    occurrences_between,
)
from budget_planner.domain.payment_frequency import PaymentFrequency

from tests.helpers import _create_expense


class TestFirstOccurrenceOnOrAfter(unittest.TestCase):
    def setUp(self):
        self.expense = _create_expense(
            start_date=date(2000, 1, 1),
            frequency=PaymentFrequency.MONTHLY
        )

    def test_returns_first_expense_occurrence(self):
        occurrence = first_occurrence_on_or_after(self.expense, date(2000, 1, 2))
        self.assertEqual(occurrence.due_date, date(2000, 2, 1))

    def test_due_date_after_expense_end_date_returns_none(self):
        self.expense.end_date = date(2001, 1, 1)
        occurrence = first_occurrence_on_or_after(self.expense, date(2002, 1, 1))
        self.assertIsNone(occurrence)

    def test_due_date_on_expense_end_date_allowed(self):
        self.expense.end_date = date(2001, 1, 1)
        occurrence = first_occurrence_on_or_after(self.expense, date(2001, 1, 1))
        self.assertEqual(occurrence.due_date, date(2001, 1, 1))
