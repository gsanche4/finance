import unittest
from datetime import date, timedelta

from budget_planner.domain.confirmation import (
    confirm_all_overdue,
    confirm_paid,
    first_unconfirmed,
    is_overdue,
    last_confirmed,
    overdue_occurrences,
    start_tracking,
    unconfirm_last,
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


class TestLastConfirmed(unittest.TestCase):
    def test_nothing_confirmed_gives_none(self):
        self.assertIsNone(last_confirmed(_monthly()))

    def test_it_is_the_occurrence_on_the_paid_through_date(self):
        expense = _monthly(paid_through=date(2026, 11, 7))

        self.assertEqual(last_confirmed(expense).due_date, date(2026, 11, 7))

    def test_tracking_with_nothing_paid_gives_none(self):
        expense = _monthly(paid_through=date(2026, 10, 6))   # day before the start

        self.assertIsNone(last_confirmed(expense))


class TestUnconfirmLast(unittest.TestCase):
    def test_undoing_an_early_payment_puts_the_bill_back_as_next(self):
        # Apple Music on the 20th, confirmed by mistake on 11/13 before it was due.
        expense = _monthly(start=date(2026, 10, 20), merchant="Apple Music")
        wrongly_paid = confirm_paid(expense, TODAY)
        self.assertEqual(first_unconfirmed(wrongly_paid, TODAY).due_date, date(2026, 12, 20))

        restored = unconfirm_last(wrongly_paid)

        self.assertEqual(first_unconfirmed(restored, TODAY).due_date, date(2026, 11, 20))
        self.assertEqual(overdue_occurrences(restored, TODAY), [])

    def test_the_paid_through_date_goes_back_one_bill(self):
        paid = _monthly(paid_through=date(2026, 11, 7))

        self.assertEqual(unconfirm_last(paid).paid_through, date(2026, 10, 7))

    def test_it_can_be_repeated_to_go_back_further(self):
        paid = _monthly(start=date(2026, 1, 7), paid_through=date(2026, 11, 7))

        twice = unconfirm_last(unconfirm_last(paid))

        self.assertEqual(twice.paid_through, date(2026, 9, 7))

    def test_going_back_past_the_first_bill_leaves_it_tracked_with_nothing_paid(self):
        first_paid = _monthly(paid_through=date(2026, 10, 7))

        undone = unconfirm_last(first_paid)

        self.assertEqual(undone.paid_through, date(2026, 10, 6))
        self.assertEqual(first_unconfirmed(undone, TODAY).due_date, date(2026, 10, 7))

    def test_undoing_after_confirming_returns_to_the_same_place(self):
        before = _monthly(paid_through=date(2026, 10, 7))

        after = unconfirm_last(confirm_paid(before, TODAY))

        self.assertEqual(after.paid_through, before.paid_through)

    def test_a_missed_bill_can_be_reopened_so_it_is_overdue_again(self):
        tracked = _monthly(paid_through=date(2026, 11, 7))     # 11/7 was marked paid

        reopened = unconfirm_last(tracked)                      # it was not paid after all

        self.assertEqual(
            [o.due_date for o in overdue_occurrences(reopened, TODAY)], [date(2026, 11, 7)]
        )

    def test_nothing_confirmed_is_an_error(self):
        with self.assertRaises(ValueError):
            unconfirm_last(_monthly())

    def test_tracking_with_nothing_paid_is_an_error(self):
        with self.assertRaises(ValueError):
            unconfirm_last(_monthly(paid_through=date(2026, 10, 6)))

    def test_for_an_ended_expense_it_goes_back_from_the_final_occurrence(self):
        done = _monthly(
            start=date(2026, 1, 7), end=date(2026, 3, 20), paid_through=date(2026, 3, 31)
        )

        self.assertEqual(unconfirm_last(done).paid_through, date(2026, 2, 7))

    def test_a_one_time_bill_goes_back_to_unpaid(self):
        bill = _create_expense(start_date=date(2026, 12, 1), frequency=PaymentFrequency.ONCE)
        paid = confirm_paid(bill, TODAY)

        undone = unconfirm_last(paid)

        self.assertEqual(first_unconfirmed(undone, TODAY).due_date, date(2026, 12, 1))

    def test_it_is_the_same_expense_and_the_original_is_not_changed(self):
        original = _monthly(paid_through=date(2026, 11, 7), merchant="NJCLASS")

        undone = unconfirm_last(original)

        self.assertEqual(undone.id, original.id)
        self.assertEqual(undone.merchant, "NJCLASS")
        self.assertEqual(original.paid_through, date(2026, 11, 7))


class TestStartTracking(unittest.TestCase):
    def test_everything_before_today_counts_as_paid(self):
        tracked = start_tracking(_monthly(), TODAY)

        self.assertEqual(tracked.paid_through, date(2026, 11, 7))
        self.assertEqual(overdue_occurrences(tracked, TODAY), [])

    def test_the_first_bill_from_today_is_still_unconfirmed(self):
        tracked = start_tracking(_monthly(), TODAY)

        self.assertEqual(first_unconfirmed(tracked, TODAY).due_date, date(2026, 12, 7))

    def test_a_bill_due_today_is_not_counted_as_paid(self):
        due_today = _monthly(start=date(2026, 9, 13))

        tracked = start_tracking(due_today, TODAY)

        self.assertEqual(first_unconfirmed(tracked, TODAY).due_date, TODAY)

    def test_a_bill_nobody_confirms_becomes_overdue_by_itself(self):
        tracked = start_tracking(_monthly(), TODAY)

        later = TODAY + timedelta(days=30)        # 12/13: the 12/7 bill was missed

        self.assertEqual(
            [o.due_date for o in overdue_occurrences(tracked, later)], [date(2026, 12, 7)]
        )

    def test_an_expense_that_is_already_tracked_is_returned_unchanged(self):
        tracked = _monthly(paid_through=date(2026, 10, 7))

        self.assertIs(start_tracking(tracked, TODAY), tracked)

    def test_an_expense_that_has_not_started_is_tracked_from_its_first_bill(self):
        future = _monthly(start=date(2026, 12, 1))

        tracked = start_tracking(future, TODAY)

        self.assertEqual(tracked.paid_through, date(2026, 11, 30))
        self.assertEqual(overdue_occurrences(tracked, TODAY), [])
        self.assertEqual(
            [o.due_date for o in overdue_occurrences(tracked, date(2026, 12, 5))],
            [date(2026, 12, 1)],
        )

    def test_an_expense_that_has_ended_has_nothing_left_to_pay(self):
        ended = _monthly(start=date(2026, 1, 7), end=date(2026, 3, 7))

        self.assertIsNone(first_unconfirmed(start_tracking(ended, TODAY), TODAY))

    def test_a_one_time_bill_already_past_counts_as_paid_and_a_future_one_does_not(self):
        past = _create_expense(start_date=date(2026, 10, 1), frequency=PaymentFrequency.ONCE)
        future = _create_expense(start_date=date(2026, 12, 1), frequency=PaymentFrequency.ONCE)

        self.assertIsNone(first_unconfirmed(start_tracking(past, TODAY), TODAY))
        self.assertEqual(
            first_unconfirmed(start_tracking(future, TODAY), TODAY).due_date, date(2026, 12, 1)
        )

    def test_the_original_expense_is_not_changed(self):
        expense = _monthly()

        start_tracking(expense, TODAY)

        self.assertIsNone(expense.paid_through)


if __name__ == "__main__":
    unittest.main()
