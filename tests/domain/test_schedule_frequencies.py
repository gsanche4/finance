import unittest
from datetime import date

from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.domain.schedule import (
    first_occurrence_on_or_after,
    occurrences_between,
)

from tests.helpers import _create_expense


class TestFirstOccurrenceByFrequency(unittest.TestCase):
    def test_daily_returns_the_day_itself_when_it_is_a_due_date(self):
        expense = _create_expense(
            start_date=date(2026, 10, 1), frequency=PaymentFrequency.DAILY
        )

        occurrence = first_occurrence_on_or_after(expense, date(2026, 10, 5))

        self.assertEqual(occurrence.due_date, date(2026, 10, 5))

    def test_weekly_returns_the_next_weekly_date(self):
        expense = _create_expense(
            start_date=date(2026, 10, 1), frequency=PaymentFrequency.WEEKLY
        )

        occurrence = first_occurrence_on_or_after(expense, date(2026, 10, 21))

        self.assertEqual(occurrence.due_date, date(2026, 10, 22))

    def test_yearly_returns_the_next_anniversary(self):
        expense = _create_expense(
            start_date=date(2025, 3, 1), frequency=PaymentFrequency.YEARLY
        )

        occurrence = first_occurrence_on_or_after(expense, date(2026, 10, 21))

        self.assertEqual(occurrence.due_date, date(2027, 3, 1))

    def test_yearly_on_feb_29_uses_feb_28_in_non_leap_years(self):
        expense = _create_expense(
            start_date=date(2024, 2, 29), frequency=PaymentFrequency.YEARLY
        )

        self.assertEqual(
            first_occurrence_on_or_after(expense, date(2027, 1, 1)).due_date,
            date(2027, 2, 28),
        )
        self.assertEqual(
            first_occurrence_on_or_after(expense, date(2028, 1, 1)).due_date,
            date(2028, 2, 29),
        )


class TestFirstOccurrenceDates(unittest.TestCase):
    def test_day_before_start_returns_the_start_date(self):
        expense = _create_expense(start_date=date(2026, 10, 6))

        occurrence = first_occurrence_on_or_after(expense, date(2026, 1, 1))

        self.assertEqual(occurrence.due_date, date(2026, 10, 6))

    def test_day_that_is_a_due_date_returns_that_same_day(self):
        expense = _create_expense(start_date=date(2026, 9, 21))

        occurrence = first_occurrence_on_or_after(expense, date(2026, 10, 21))

        self.assertEqual(occurrence.due_date, date(2026, 10, 21))

    def test_returned_occurrence_holds_the_expense(self):
        expense = _create_expense()

        occurrence = first_occurrence_on_or_after(expense, date(2030, 1, 1))

        self.assertIs(occurrence.expense, expense)


class TestMonthEndAnchoring(unittest.TestCase):
    def setUp(self):
        self.expense = _create_expense(start_date=date(2026, 1, 31))

    def test_short_month_uses_its_last_day(self):
        occurrence = first_occurrence_on_or_after(self.expense, date(2026, 2, 1))

        self.assertEqual(occurrence.due_date, date(2026, 2, 28))

    def test_the_31st_comes_back_after_a_short_month(self):
        occurrence = first_occurrence_on_or_after(self.expense, date(2026, 3, 1))

        self.assertEqual(occurrence.due_date, date(2026, 3, 31))

    def test_30_day_month_uses_the_30th(self):
        occurrence = first_occurrence_on_or_after(self.expense, date(2026, 4, 1))

        self.assertEqual(occurrence.due_date, date(2026, 4, 30))


class TestOccurrencesBetween(unittest.TestCase):
    def test_both_ends_of_the_range_are_inclusive(self):
        expense = _create_expense(start_date=date(2026, 1, 15))

        occurrences = occurrences_between(
            expense, date(2026, 2, 15), date(2026, 4, 15)
        )

        self.assertEqual(
            [o.due_date for o in occurrences],
            [date(2026, 2, 15), date(2026, 3, 15), date(2026, 4, 15)],
        )

    def test_weekly_expense_returns_every_week_in_the_range(self):
        expense = _create_expense(
            start_date=date(2026, 10, 1), frequency=PaymentFrequency.WEEKLY
        )

        occurrences = occurrences_between(
            expense, date(2026, 10, 1), date(2026, 10, 31)
        )

        self.assertEqual(
            [o.due_date for o in occurrences],
            [date(2026, 10, d) for d in (1, 8, 15, 22, 29)],
        )

    def test_range_that_ends_before_the_expense_starts_is_empty(self):
        expense = _create_expense(start_date=date(2026, 6, 1))

        self.assertEqual(
            occurrences_between(expense, date(2025, 1, 1), date(2025, 12, 31)),
            [],
        )

    def test_range_that_starts_after_the_expense_ended_is_empty(self):
        expense = _create_expense(
            start_date=date(2026, 1, 1), end_date=date(2026, 3, 1)
        )

        self.assertEqual(
            occurrences_between(expense, date(2026, 6, 1), date(2026, 12, 31)),
            [],
        )

    def test_occurrences_stop_at_the_end_date_inclusive(self):
        expense = _create_expense(
            start_date=date(2026, 1, 15), end_date=date(2026, 3, 15)
        )

        occurrences = occurrences_between(
            expense, date(2026, 1, 1), date(2026, 12, 31)
        )

        self.assertEqual(
            [o.due_date for o in occurrences],
            [date(2026, 1, 15), date(2026, 2, 15), date(2026, 3, 15)],
        )

    def test_range_with_first_day_after_last_day_is_empty(self):
        expense = _create_expense(start_date=date(2026, 1, 1))

        self.assertEqual(
            occurrences_between(expense, date(2026, 10, 31), date(2026, 10, 1)),
            [],
        )

    def test_range_without_a_due_date_in_it_is_empty(self):
        expense = _create_expense(start_date=date(2026, 1, 15))

        self.assertEqual(
            occurrences_between(expense, date(2026, 2, 16), date(2026, 3, 14)),
            [],
        )
