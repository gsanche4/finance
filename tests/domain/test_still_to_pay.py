import unittest
from datetime import date

from budget_planner.domain.money import Money
from budget_planner.domain.pay_window import StillToPay, pay_window, still_to_pay
from budget_planner.domain.paycheck import Paycheck
from budget_planner.domain.payment_frequency import PaymentFrequency

from tests.helpers import _create_expense

TODAY = date(2026, 11, 13)
# Two checks make the window 11/10 up to (not including) 11/24.
PAYCHECKS = [
    Paycheck(source="Acme", check_date=date(2026, 11, 10), amount=Money.from_str("1000.00")),
    Paycheck(source="Acme", check_date=date(2026, 11, 24), amount=Money.from_str("1000.00")),
]


def _bill(day, amount="10.00", paid_through=None, **overrides):
    """A monthly bill on the given day of the month, due first on 2026-<day>."""
    fields = {
        "start_date": day, "merchant": "Bill", "amount": Money.from_str(amount),
        "paid_through": paid_through,
    }
    fields.update(overrides)
    return _create_expense(**fields)


def _still(expenses, today=TODAY) -> StillToPay:
    return still_to_pay(pay_window(date(2026, 11, 10), PAYCHECKS, expenses), expenses, today)


class TestWhatCounts(unittest.TestCase):
    def test_an_unpaid_bill_later_in_the_window_counts(self):
        bill = _bill(date(2026, 11, 20), "29.99", paid_through=date(2026, 10, 20))
        result = _still([bill])

        self.assertEqual([o.due_date for o in result.upcoming], [date(2026, 11, 20)])
        self.assertEqual(result.total, Money.from_str("29.99"))

    def test_a_bill_confirmed_paid_is_left_out(self):
        paid = _bill(date(2026, 11, 20), paid_through=date(2026, 11, 20))
        self.assertEqual(_still([paid]).occurrences, [])

    def test_a_bill_paid_ahead_is_left_out(self):
        ahead = _bill(date(2026, 11, 20), paid_through=date(2026, 12, 20))
        self.assertEqual(_still([ahead]).occurrences, [])

    def test_a_bill_due_after_the_window_is_not_counted_yet(self):
        later = _bill(date(2026, 11, 24), paid_through=date(2026, 10, 24))
        self.assertEqual(_still([later]).occurrences, [])

    def test_a_bill_due_on_the_last_day_of_the_window_counts(self):
        last = _bill(date(2026, 11, 23), paid_through=date(2026, 10, 23))
        self.assertEqual(len(_still([last]).upcoming), 1)

    def test_a_bill_due_today_is_upcoming_not_overdue(self):
        today = _bill(TODAY, paid_through=date(2026, 10, 13))
        result = _still([today])
        self.assertEqual((len(result.overdue), len(result.upcoming)), (0, 1))

    def test_an_overdue_bill_inside_the_window_counts_as_overdue(self):
        late = _bill(date(2026, 11, 11), "40.00", paid_through=date(2026, 10, 11))
        result = _still([late])

        self.assertEqual([o.due_date for o in result.overdue], [date(2026, 11, 11)])
        self.assertEqual(result.overdue_total, Money.from_str("40.00"))

    def test_an_overdue_bill_from_before_the_window_counts_too(self):
        carried = _bill(date(2026, 11, 7), "66.99", paid_through=date(2026, 10, 7))
        result = _still([carried])

        self.assertEqual([o.due_date for o in result.overdue], [date(2026, 11, 7)])
        self.assertEqual(result.total, Money.from_str("66.99"))

    def test_a_bill_not_tracked_yet_counts_only_from_today(self):
        before = _bill(date(2026, 11, 11))            # earlier in the window, nothing confirmed
        after = _bill(date(2026, 11, 20))

        result = _still([before, after])

        self.assertEqual([o.due_date for o in result.occurrences], [date(2026, 11, 20)])

    def test_a_repeating_bill_counts_every_unpaid_occurrence_in_the_window(self):
        weekly = _bill(date(2026, 10, 30), "5.00", frequency=PaymentFrequency.WEEKLY,
                       paid_through=date(2026, 11, 6))
        # unpaid: 11/13 (today), 11/20 (11/27 is after the window)
        self.assertEqual([o.due_date for o in _still([weekly]).upcoming], [date(2026, 11, 13), date(2026, 11, 20)])

    def test_a_weekly_bill_late_for_a_while_counts_each_missed_one(self):
        weekly = _bill(date(2026, 10, 30), "5.00", frequency=PaymentFrequency.WEEKLY,
                       paid_through=date(2026, 10, 30))
        # overdue: 11/6; today 11/13; and 11/20
        result = _still([weekly])
        self.assertEqual((len(result.overdue), len(result.upcoming)), (1, 2))

    def test_a_bill_that_has_ended_is_left_out(self):
        ended = _bill(date(2026, 9, 20), end_date=date(2026, 10, 20), paid_through=date(2026, 10, 20))
        self.assertEqual(_still([ended]).occurrences, [])

    def test_nothing_to_pay_is_zero(self):
        result = _still([])
        self.assertEqual((result.total, result.occurrences), (Money.zero(), []))


class TestTotals(unittest.TestCase):
    def test_totals_add_up_and_are_split_into_overdue_and_upcoming(self):
        bills = [
            _bill(date(2026, 11, 7), "66.99", paid_through=date(2026, 10, 7), merchant="Loan"),
            _bill(date(2026, 11, 15), "50.00", merchant="Dentist"),
            _bill(date(2026, 11, 20), "29.99", merchant="Gym"),
        ]
        result = _still(bills)

        self.assertEqual(result.overdue_total, Money.from_str("66.99"))
        self.assertEqual(result.upcoming_total, Money.from_str("79.99"))
        self.assertEqual(result.total, Money.from_str("146.98"))

    def test_bills_are_listed_oldest_first(self):
        bills = [_bill(date(2026, 11, 20), merchant="B"), _bill(date(2026, 11, 15), merchant="A")]
        self.assertEqual([o.due_date.day for o in _still(bills).occurrences], [15, 20])
