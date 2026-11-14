import unittest
from datetime import date

from budget_planner.domain.money import Money
from budget_planner.domain.pay_window import (
    check_dates,
    current_pay_window,
    pay_window,
)
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.domain.paycheck import Paycheck

from tests.helpers import _create_expense

NOV_6 = date(2026, 11, 6)
NOV_20 = date(2026, 11, 20)


def _paycheck(check_date: date, amount: str = "1000.00", source: str = "Acme"):
    return Paycheck(
        source=source, check_date=check_date, amount=Money.from_str(amount)
    )


def _bill(due: date, amount: str = "10.00", merchant: str = "Bill"):
    """A one-time expense due on `due`."""
    return _create_expense(
        start_date=due, frequency=PaymentFrequency.ONCE,
        amount=Money.from_str(amount), merchant=merchant,
    )


class TestCheckDates(unittest.TestCase):
    def test_no_paychecks_gives_no_dates(self):
        self.assertEqual(check_dates([]), [])

    def test_dates_are_sorted_earliest_first(self):
        paychecks = [_paycheck(NOV_20), _paycheck(NOV_6)]

        self.assertEqual(check_dates(paychecks), [NOV_6, NOV_20])

    def test_two_paychecks_on_one_day_give_one_date(self):
        paychecks = [_paycheck(NOV_6), _paycheck(NOV_6, source="Side gig")]

        self.assertEqual(check_dates(paychecks), [NOV_6])


class TestWindowRange(unittest.TestCase):
    def test_runs_from_the_check_date_to_the_next_check_date(self):
        paychecks = [_paycheck(NOV_6), _paycheck(NOV_20)]

        window = pay_window(NOV_6, paychecks, [])

        self.assertEqual(window.date_range.start, NOV_6)
        self.assertEqual(window.date_range.end, NOV_20)
        self.assertEqual(window.date_range.days, 14)

    def test_with_no_later_check_it_covers_one_month(self):
        window = pay_window(NOV_20, [_paycheck(NOV_6), _paycheck(NOV_20)], [])

        self.assertEqual(window.date_range.end, date(2026, 12, 20))

    def test_the_next_check_is_the_next_distinct_date_not_a_same_day_paycheck(self):
        paychecks = [
            _paycheck(NOV_6), _paycheck(NOV_6, source="Side gig"),
            _paycheck(NOV_20),
        ]

        window = pay_window(NOV_6, paychecks, [])

        self.assertEqual(window.date_range.end, NOV_20)

    def test_checks_further_ahead_do_not_end_the_window_early(self):
        paychecks = [_paycheck(NOV_6), _paycheck(NOV_20), _paycheck(date(2026, 12, 4))]

        self.assertEqual(pay_window(NOV_6, paychecks, []).date_range.end, NOV_20)


class TestWindowIncome(unittest.TestCase):
    def test_income_is_the_paycheck_on_the_check_date(self):
        paychecks = [_paycheck(NOV_6, "1200.00"), _paycheck(NOV_20, "1300.00")]

        window = pay_window(NOV_6, paychecks, [])

        self.assertEqual(window.income, Money.from_str("1200.00"))
        self.assertEqual(len(window.paychecks), 1)

    def test_several_paychecks_on_the_same_day_are_added_up(self):
        paychecks = [
            _paycheck(NOV_6, "1200.00"),
            _paycheck(NOV_6, "300.50", source="Side gig"),
            _paycheck(NOV_20, "1300.00"),
        ]

        window = pay_window(NOV_6, paychecks, [])

        self.assertEqual(window.income, Money.from_str("1500.50"))

    def test_a_date_with_no_paycheck_has_no_income(self):
        window = pay_window(date(2026, 11, 10), [_paycheck(NOV_6)], [])

        self.assertEqual(window.income, Money.zero())


class TestWindowExpenses(unittest.TestCase):
    def setUp(self):
        self.paychecks = [_paycheck(NOV_6), _paycheck(NOV_20)]

    def test_a_bill_due_on_the_check_date_belongs_to_the_window_that_starts_there(self):
        window = pay_window(NOV_6, self.paychecks, [_bill(NOV_6, "40.00")])

        self.assertEqual(window.expenses_total, Money.from_str("40.00"))

    def test_a_bill_due_on_the_next_check_date_belongs_to_the_next_window(self):
        bill = _bill(NOV_20, "40.00")

        first = pay_window(NOV_6, self.paychecks, [bill])
        second = pay_window(NOV_20, self.paychecks, [bill])

        self.assertEqual(first.expenses_total, Money.zero())
        self.assertEqual(second.expenses_total, Money.from_str("40.00"))

    def test_a_bill_the_day_before_the_next_check_is_inside(self):
        window = pay_window(NOV_6, self.paychecks, [_bill(date(2026, 11, 19))])

        self.assertEqual(len(window.occurrences), 1)

    def test_a_bill_before_the_window_is_not_counted(self):
        window = pay_window(NOV_6, self.paychecks, [_bill(date(2026, 11, 5))])

        self.assertEqual(window.occurrences, [])

    def test_a_weekly_expense_counts_every_week_in_the_window(self):
        weekly = _create_expense(
            start_date=NOV_6, frequency=PaymentFrequency.WEEKLY,
            amount=Money.from_str("10.00"),
        )

        window = pay_window(NOV_6, self.paychecks, [weekly])

        self.assertEqual(len(window.occurrences), 2)
        self.assertEqual(window.expenses_total, Money.from_str("20.00"))

    def test_an_expense_that_ended_before_the_window_is_left_out(self):
        ended = _create_expense(
            start_date=date(2026, 1, 8), end_date=date(2026, 3, 8),
        )

        self.assertEqual(pay_window(NOV_6, self.paychecks, [ended]).occurrences, [])

    def test_occurrences_are_in_date_order(self):
        late = _bill(date(2026, 11, 18), merchant="Late")
        early = _bill(date(2026, 11, 8), merchant="Early")

        window = pay_window(NOV_6, self.paychecks, [late, early])

        self.assertEqual(
            [o.expense.merchant for o in window.occurrences], ["Early", "Late"]
        )

    def test_no_expenses_gives_a_zero_total(self):
        window = pay_window(NOV_6, self.paychecks, [])

        self.assertEqual(window.expenses_total, Money.zero())
        self.assertEqual(window.occurrences, [])


class TestLeftover(unittest.TestCase):
    def test_leftover_is_income_minus_expenses(self):
        paychecks = [_paycheck(NOV_6, "1200.00"), _paycheck(NOV_20)]
        bills = [_bill(date(2026, 11, 10), "100.00"), _bill(date(2026, 11, 12), "49.99")]

        window = pay_window(NOV_6, paychecks, bills)

        self.assertEqual(window.leftover, Money.from_str("1050.01"))

    def test_leftover_can_be_negative(self):
        paychecks = [_paycheck(NOV_6, "100.00"), _paycheck(NOV_20)]

        window = pay_window(NOV_6, paychecks, [_bill(date(2026, 11, 10), "150.00")])

        self.assertEqual(window.leftover, Money.from_str("-50.00"))

    def test_leftover_is_exact_to_the_cent(self):
        paychecks = [_paycheck(NOV_6, "0.30"), _paycheck(NOV_20)]
        bills = [_bill(date(2026, 11, 7), "0.10"), _bill(date(2026, 11, 8), "0.20")]

        self.assertEqual(pay_window(NOV_6, paychecks, bills).leftover, Money.zero())


class TestCurrentPayWindow(unittest.TestCase):
    def setUp(self):
        self.paychecks = [_paycheck(NOV_6), _paycheck(NOV_20)]

    def current(self, today: date):
        return current_pay_window(self.paychecks, [], today)

    def test_no_paychecks_means_no_window(self):
        self.assertIsNone(current_pay_window([], [], NOV_6))

    def test_before_the_first_paycheck_there_is_no_window(self):
        self.assertIsNone(self.current(date(2026, 11, 5)))

    def test_on_a_check_date_the_window_that_starts_there_is_current(self):
        self.assertEqual(self.current(NOV_6).date_range.start, NOV_6)

    def test_in_the_middle_of_a_window(self):
        self.assertEqual(self.current(date(2026, 11, 13)).date_range.start, NOV_6)

    def test_the_day_before_the_next_check_is_still_the_old_window(self):
        self.assertEqual(self.current(date(2026, 11, 19)).date_range.start, NOV_6)

    def test_on_the_next_check_date_the_new_window_is_current(self):
        self.assertEqual(self.current(NOV_20).date_range.start, NOV_20)

    def test_the_last_day_of_the_final_one_month_window_is_still_covered(self):
        self.assertEqual(self.current(date(2026, 12, 19)).date_range.start, NOV_20)

    def test_a_month_after_the_last_paycheck_nothing_covers_today(self):
        self.assertIsNone(self.current(date(2026, 12, 20)))

    def test_the_window_includes_that_windows_expenses(self):
        bill = _bill(date(2026, 11, 8), "25.00")

        window = current_pay_window(self.paychecks, [bill], date(2026, 11, 13))

        self.assertEqual(window.expenses_total, Money.from_str("25.00"))


def _weekly(start: date, amount: str, paid_through: date | None):
    return _create_expense(
        start_date=start, frequency=PaymentFrequency.WEEKLY,
        amount=Money.from_str(amount), paid_through=paid_through,
        merchant="Weekly",
    )


class TestOverdueInTheCurrentWindow(unittest.TestCase):
    """The window runs 11/6 to 11/19; today is 11/13."""

    TODAY = date(2026, 11, 13)

    def setUp(self):
        self.paychecks = [_paycheck(NOV_6, "1000.00"), _paycheck(NOV_20)]
        # Due 10/23, 10/30 (before the window), 11/6 and 11/13 (inside it), 11/20.
        # Nothing confirmed after 10/16.
        self.weekly = _weekly(date(2026, 10, 2), "10.00", date(2026, 10, 16))

    def current(self, expenses):
        return current_pay_window(self.paychecks, expenses, self.TODAY)

    def test_overdue_bills_from_before_the_window_are_carried_into_it(self):
        window = self.current([self.weekly])

        self.assertEqual(
            [o.due_date for o in window.overdue], [date(2026, 10, 23), date(2026, 10, 30)]
        )
        self.assertEqual(window.overdue_total, Money.from_str("20.00"))

    def test_the_carried_amount_is_part_of_the_expenses_and_leftover(self):
        window = self.current([self.weekly])

        # 2 carried + 11/6 and 11/13 inside the window (11/13 is due today).
        self.assertEqual(window.expenses_total, Money.from_str("40.00"))
        self.assertEqual(window.leftover, Money.from_str("960.00"))

    def test_overdue_bills_inside_the_window_are_not_counted_twice(self):
        window = self.current([self.weekly])

        self.assertEqual(
            [o.due_date for o in window.occurrences], [date(2026, 11, 6), date(2026, 11, 13)]
        )
        self.assertNotIn(date(2026, 11, 6), [o.due_date for o in window.overdue])

    def test_bills_confirmed_as_paid_are_not_carried(self):
        paid_up = _weekly(date(2026, 10, 2), "10.00", date(2026, 10, 30))

        window = self.current([paid_up])

        self.assertEqual(window.overdue, [])

    def test_with_nothing_confirmed_nothing_is_carried(self):
        untracked = _weekly(date(2026, 10, 2), "10.00", None)

        self.assertEqual(self.current([untracked]).overdue, [])

    def test_a_window_looked_up_by_check_date_carries_nothing(self):
        window = pay_window(NOV_6, self.paychecks, [self.weekly])

        self.assertEqual(window.overdue, [])
        self.assertEqual(window.expenses_total, Money.from_str("20.00"))

    def test_without_any_overdue_bills_the_window_is_unchanged(self):
        window = self.current([_bill(date(2026, 11, 8), "25.00")])

        self.assertEqual(window.overdue, [])
        self.assertEqual(window.expenses_total, Money.from_str("25.00"))


if __name__ == "__main__":
    unittest.main()
