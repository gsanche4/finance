import unittest
from datetime import date

from budget_planner.domain.confirmation import (
    confirm_all_overdue,
    confirm_paid,
    first_unconfirmed,
    is_overdue,
    overdue_occurrences,
)
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.payment_frequency import PaymentFrequency

from tests.helpers import _create_expense

TODAY = date(2026, 11, 13)


def _monthly(paid_through=None, start=date(2026, 10, 7), end=None, **overrides):
    return _create_expense(
        start_date=start, end_date=end, paid_through=paid_through, **overrides
    )


def _due_dates(occurrences):
    return [o.due_date for o in occurrences]


class TestFirstUnconfirmed(unittest.TestCase):
    def test_with_nothing_confirmed_it_is_the_first_occurrence_from_today(self):
        occurrence = first_unconfirmed(_monthly(), TODAY)

        self.assertEqual(occurrence.due_date, date(2026, 12, 7))

    def test_a_bill_due_today_counts_as_unconfirmed_today(self):
        occurrence = first_unconfirmed(_monthly(start=date(2026, 9, 13)), TODAY)

        self.assertEqual(occurrence.due_date, TODAY)

    def test_a_missed_payment_stays_the_first_unconfirmed_even_though_it_has_passed(self):
        # Paid the 10/7 bill, not yet the 11/7 one.
        occurrence = first_unconfirmed(_monthly(paid_through=date(2026, 10, 7)), TODAY)

        self.assertEqual(occurrence.due_date, date(2026, 11, 7))

    def test_once_the_missed_payment_is_confirmed_the_next_one_is_first(self):
        occurrence = first_unconfirmed(_monthly(paid_through=date(2026, 11, 7)), TODAY)

        self.assertEqual(occurrence.due_date, date(2026, 12, 7))

    def test_several_missed_payments_start_from_the_oldest(self):
        expense = _monthly(paid_through=date(2026, 8, 7), start=date(2026, 1, 7))

        self.assertEqual(first_unconfirmed(expense, TODAY).due_date, date(2026, 9, 7))

    def test_a_bill_paid_ahead_skips_to_the_one_after(self):
        expense = _monthly(paid_through=date(2026, 12, 7))

        self.assertEqual(first_unconfirmed(expense, TODAY).due_date, date(2027, 1, 7))

    def test_a_fully_paid_ended_expense_has_none_left(self):
        expense = _monthly(
            start=date(2026, 1, 7), end=date(2026, 3, 7), paid_through=date(2026, 3, 7)
        )

        self.assertIsNone(first_unconfirmed(expense, TODAY))

    def test_an_ended_expense_nothing_was_tracked_for_has_none_left(self):
        expense = _monthly(start=date(2026, 1, 7), end=date(2026, 3, 7))

        self.assertIsNone(first_unconfirmed(expense, TODAY))

    def test_a_one_time_bill_in_the_future_is_unconfirmed_until_confirmed(self):
        bill = _create_expense(
            start_date=date(2026, 12, 1), frequency=PaymentFrequency.ONCE
        )

        self.assertEqual(first_unconfirmed(bill, TODAY).due_date, date(2026, 12, 1))

    def test_a_confirmed_one_time_bill_has_none_left(self):
        bill = _create_expense(
            start_date=date(2026, 12, 1), frequency=PaymentFrequency.ONCE,
            paid_through=date(2026, 12, 1),
        )

        self.assertIsNone(first_unconfirmed(bill, TODAY))

    def test_a_past_one_time_bill_marked_as_tracked_is_unconfirmed(self):
        bill = _create_expense(
            start_date=date(2026, 11, 1), frequency=PaymentFrequency.ONCE,
            paid_through=date(2026, 10, 1),
        )

        self.assertEqual(first_unconfirmed(bill, TODAY).due_date, date(2026, 11, 1))


class TestOverdueOccurrences(unittest.TestCase):
    def test_nothing_confirmed_means_nothing_is_overdue(self):
        self.assertEqual(overdue_occurrences(_monthly(start=date(2024, 1, 1)), TODAY), [])

    def test_a_missed_payment_is_overdue(self):
        expense = _monthly(paid_through=date(2026, 10, 7))

        self.assertEqual(_due_dates(overdue_occurrences(expense, TODAY)), [date(2026, 11, 7)])

    def test_every_missed_payment_is_listed_oldest_first(self):
        expense = _monthly(paid_through=date(2026, 8, 7), start=date(2026, 1, 7))

        self.assertEqual(
            _due_dates(overdue_occurrences(expense, TODAY)),
            [date(2026, 9, 7), date(2026, 10, 7), date(2026, 11, 7)],
        )

    def test_a_bill_due_today_is_not_overdue_yet(self):
        expense = _monthly(paid_through=date(2026, 10, 7))

        self.assertEqual(overdue_occurrences(expense, date(2026, 11, 7)), [])

    def test_the_day_after_the_due_date_it_is_overdue(self):
        expense = _monthly(paid_through=date(2026, 10, 7))

        self.assertEqual(
            _due_dates(overdue_occurrences(expense, date(2026, 11, 8))), [date(2026, 11, 7)]
        )

    def test_a_bill_paid_up_to_yesterday_has_nothing_overdue(self):
        expense = _monthly(start=date(2026, 9, 13), paid_through=date(2026, 10, 13))

        self.assertEqual(overdue_occurrences(expense, TODAY), [])

    def test_a_weekly_bill_counts_every_missed_week(self):
        expense = _create_expense(
            start_date=date(2026, 10, 1), frequency=PaymentFrequency.WEEKLY,
            paid_through=date(2026, 10, 15),
        )

        self.assertEqual(
            _due_dates(overdue_occurrences(expense, TODAY)),
            [date(2026, 10, 22), date(2026, 10, 29), date(2026, 11, 5), date(2026, 11, 12)],
        )

    def test_overdue_stops_at_the_expense_end_date(self):
        expense = _monthly(
            start=date(2026, 1, 7), end=date(2026, 9, 7), paid_through=date(2026, 6, 7)
        )

        self.assertEqual(
            _due_dates(overdue_occurrences(expense, TODAY)),
            [date(2026, 7, 7), date(2026, 8, 7), date(2026, 9, 7)],
        )


class TestIsOverdue(unittest.TestCase):
    def occurrence(self, due, **expense_fields):
        return ExpenseOccurrence(expense=_monthly(**expense_fields), due_date=due)

    def test_past_due_and_not_confirmed(self):
        late = self.occurrence(date(2026, 11, 7), paid_through=date(2026, 10, 7))

        self.assertTrue(is_overdue(late, TODAY))

    def test_confirmed_bills_are_not_overdue(self):
        paid = self.occurrence(date(2026, 11, 7), paid_through=date(2026, 11, 7))

        self.assertFalse(is_overdue(paid, TODAY))

    def test_a_bill_due_today_is_not_overdue(self):
        due_today = self.occurrence(TODAY, paid_through=date(2026, 10, 13))

        self.assertFalse(is_overdue(due_today, TODAY))

    def test_a_bill_due_in_the_future_is_not_overdue(self):
        self.assertFalse(is_overdue(
            self.occurrence(date(2026, 12, 7), paid_through=date(2026, 10, 7)), TODAY))

    def test_with_nothing_confirmed_nothing_is_overdue(self):
        self.assertFalse(is_overdue(self.occurrence(date(2026, 11, 7)), TODAY))


class TestConfirmPaid(unittest.TestCase):
    def test_a_missed_payment_is_marked_paid_and_the_next_one_becomes_first(self):
        expense = _monthly(paid_through=date(2026, 10, 7))

        paid = confirm_paid(expense, TODAY)

        self.assertEqual(paid.paid_through, date(2026, 11, 7))
        self.assertEqual(first_unconfirmed(paid, TODAY).due_date, date(2026, 12, 7))

    def test_with_nothing_confirmed_the_upcoming_bill_is_marked_paid(self):
        paid = confirm_paid(_monthly(), TODAY)

        self.assertEqual(paid.paid_through, date(2026, 12, 7))

    def test_confirming_again_moves_forward_one_more_bill(self):
        expense = _monthly(paid_through=date(2026, 8, 7), start=date(2026, 1, 7))

        once = confirm_paid(expense, TODAY)
        twice = confirm_paid(once, TODAY)

        self.assertEqual(once.paid_through, date(2026, 9, 7))
        self.assertEqual(twice.paid_through, date(2026, 10, 7))

    def test_the_original_expense_is_not_changed(self):
        expense = _monthly(paid_through=date(2026, 10, 7))

        confirm_paid(expense, TODAY)

        self.assertEqual(expense.paid_through, date(2026, 10, 7))

    def test_it_is_the_same_expense_with_only_the_paid_date_changed(self):
        expense = _monthly(paid_through=date(2026, 10, 7), merchant="NJCLASS")

        paid = confirm_paid(expense, TODAY)

        self.assertEqual(paid.id, expense.id)
        self.assertEqual(paid.merchant, "NJCLASS")
        self.assertEqual(paid.amount, expense.amount)

    def test_nothing_left_to_confirm_is_an_error(self):
        done = _monthly(
            start=date(2026, 1, 7), end=date(2026, 3, 7), paid_through=date(2026, 3, 7)
        )

        with self.assertRaises(ValueError):
            confirm_paid(done, TODAY)

    def test_confirming_a_one_time_bill_removes_it(self):
        bill = _create_expense(
            start_date=date(2026, 12, 1), frequency=PaymentFrequency.ONCE
        )

        paid = confirm_paid(bill, TODAY)

        self.assertIsNone(first_unconfirmed(paid, TODAY))


class TestConfirmAllOverdue(unittest.TestCase):
    def test_every_missed_payment_is_marked_paid(self):
        expense = _monthly(paid_through=date(2026, 8, 7), start=date(2026, 1, 7))

        paid = confirm_all_overdue(expense, TODAY)

        self.assertEqual(paid.paid_through, date(2026, 11, 7))
        self.assertEqual(overdue_occurrences(paid, TODAY), [])

    def test_the_upcoming_bill_is_left_unconfirmed(self):
        expense = _monthly(paid_through=date(2026, 10, 7))

        paid = confirm_all_overdue(expense, TODAY)

        self.assertEqual(first_unconfirmed(paid, TODAY).due_date, date(2026, 12, 7))

    def test_an_expense_with_nothing_overdue_is_returned_unchanged(self):
        expense = _monthly()

        self.assertIs(confirm_all_overdue(expense, TODAY), expense)


class TestPaidThroughOnExpense(unittest.TestCase):
    def test_it_defaults_to_nothing_confirmed(self):
        self.assertIsNone(_create_expense().paid_through)

    def test_it_can_be_before_the_start_date_to_track_an_already_late_bill(self):
        _create_expense(start_date=date(2026, 11, 1), paid_through=date(2026, 10, 1))


if __name__ == "__main__":
    unittest.main()
