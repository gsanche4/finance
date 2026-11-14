import unittest
from datetime import date

from budget_planner.domain.next_occurrences import next_occurrences
from budget_planner.domain.payment_frequency import PaymentFrequency

from tests.helpers import _create_expense

TODAY = date(2026, 10, 21)


class TestNextOccurrences(unittest.TestCase):
    def test_empty_list_returns_empty_list(self):
        self.assertEqual(next_occurrences([], TODAY), [])

    def test_returns_one_occurrence_per_expense(self):
        expenses = [
            _create_expense(merchant="A", start_date=date(2026, 1, 25)),
            _create_expense(merchant="B", start_date=date(2026, 1, 5)),
        ]

        occurrences = next_occurrences(expenses, TODAY)

        self.assertEqual(len(occurrences), 2)

    def test_sorted_with_soonest_due_date_first(self):
        later = _create_expense(merchant="Later", start_date=date(2026, 9, 25))
        sooner = _create_expense(merchant="Sooner", start_date=date(2026, 9, 22))

        occurrences = next_occurrences([later, sooner], TODAY)

        self.assertEqual(
            [o.expense.merchant for o in occurrences], ["Sooner", "Later"]
        )
        self.assertEqual(
            [o.due_date for o in occurrences],
            [date(2026, 10, 22), date(2026, 10, 25)],
        )

    def test_expense_due_today_is_included_with_todays_date(self):
        due_today = _create_expense(start_date=date(2026, 9, 21))

        occurrences = next_occurrences([due_today], TODAY)

        self.assertEqual(occurrences[0].due_date, TODAY)

    def test_ended_expenses_are_left_out(self):
        ended = _create_expense(
            start_date=date(2026, 1, 1), end_date=date(2026, 3, 1)
        )
        active = _create_expense(merchant="Active")

        occurrences = next_occurrences([ended, active], TODAY)

        self.assertEqual([o.expense for o in occurrences], [active])

    def test_all_expenses_ended_returns_empty_list(self):
        ended = _create_expense(
            start_date=date(2026, 1, 1), end_date=date(2026, 3, 1)
        )

        self.assertEqual(next_occurrences([ended], TODAY), [])

    def test_same_due_date_keeps_input_order(self):
        first = _create_expense(merchant="First", start_date=date(2026, 9, 25))
        second = _create_expense(merchant="Second", start_date=date(2026, 9, 25))

        occurrences = next_occurrences([first, second], TODAY)

        self.assertEqual(
            [o.expense.merchant for o in occurrences], ["First", "Second"]
        )

    def test_does_not_change_the_list_it_is_given(self):
        later = _create_expense(merchant="Later", start_date=date(2026, 9, 25))
        sooner = _create_expense(merchant="Sooner", start_date=date(2026, 9, 22))
        expenses = [later, sooner]

        next_occurrences(expenses, TODAY)

        self.assertEqual(expenses, [later, sooner])

    def test_non_monthly_expense_uses_its_own_frequency(self):
        weekly = _create_expense(
            start_date=date(2026, 10, 1), frequency=PaymentFrequency.WEEKLY
        )

        occurrences = next_occurrences([weekly], TODAY)

        self.assertEqual(occurrences[0].due_date, date(2026, 10, 22))


class TestUnconfirmedBills(unittest.TestCase):
    def test_a_missed_payment_is_listed_first_even_though_it_has_passed(self):
        missed = _create_expense(
            merchant="Missed", start_date=date(2026, 10, 7),
            paid_through=date(2026, 10, 7),
        )
        upcoming = _create_expense(merchant="Upcoming", start_date=date(2026, 9, 25))

        occurrences = next_occurrences([upcoming, missed], date(2026, 11, 13))

        self.assertEqual(
            [(o.expense.merchant, o.due_date) for o in occurrences],
            [("Missed", date(2026, 11, 7)), ("Upcoming", date(2026, 11, 25))],
        )

    def test_a_fully_paid_expense_is_left_out(self):
        done = _create_expense(
            start_date=date(2026, 1, 7), end_date=date(2026, 3, 7),
            paid_through=date(2026, 3, 7),
        )

        self.assertEqual(next_occurrences([done], TODAY), [])

    def test_a_bill_paid_ahead_shows_the_one_after(self):
        ahead = _create_expense(
            start_date=date(2026, 1, 25), paid_through=date(2026, 10, 25),
        )

        occurrence = next_occurrences([ahead], TODAY)[0]

        self.assertEqual(occurrence.due_date, date(2026, 11, 25))
