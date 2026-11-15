import unittest
from datetime import date
from decimal import Decimal

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.storage.expense_csv import load_expenses
from budget_planner.web.dashboard import dashboard_view

from tests.helpers import _create_expense
from tests.web.helpers import EXPENSES, TODAY, WebTestCase


def _paycheck(check_date: date, amount: str = "1200.00") -> Paycheck:
    return Paycheck(source="Acme", check_date=check_date, amount=Money.from_str(amount))


class TestDashboardView(WebTestCase):
    def setUp(self):
        super().setUp()
        from budget_planner.storage.paycheck_csv import load_paychecks
        self.expenses_loaded = self.load()
        self.paychecks_loaded = load_paychecks(self.paychecks_path)
        self.view = dashboard_view(self.expenses_loaded, self.paychecks_loaded, TODAY)

    def test_upcoming_expenses_are_soonest_first_with_overdue_first(self):
        merchants = [r.occurrence.expense.merchant for r in self.view.upcoming]

        self.assertEqual(merchants, ["NJCLASS", "Dentist", "Gym", "Phone Co"])

    def test_the_missed_bill_is_overdue_and_the_others_are_not(self):
        flags = {r.occurrence.expense.merchant: r.overdue for r in self.view.upcoming}

        self.assertEqual(flags, {"NJCLASS": True, "Dentist": False, "Gym": False, "Phone Co": False})

    def test_bills_due_inside_the_current_pay_window_are_flagged(self):
        flags = {r.occurrence.expense.merchant: r.in_window for r in self.view.upcoming}

        # The window is 11/10 to 11/23: Dentist (11/15) and Gym (11/20) fall in it.
        self.assertEqual(flags, {"NJCLASS": False, "Dentist": True, "Gym": True, "Phone Co": False})

    def test_the_counts(self):
        self.assertEqual(self.view.overdue_count, 1)
        self.assertEqual(self.view.untracked_count, 3)

    def test_the_upcoming_total_adds_every_row(self):
        self.assertEqual(self.view.upcoming_total, Money.from_str("181.98"))

    def test_categories_are_biggest_first_with_their_share_of_the_month(self):
        rows = [(c.category, c.total, c.share) for c in self.view.categories]

        self.assertEqual(rows, [
            ("loan", Money.from_str("66.99"), Decimal("36.8")),
            ("health", Money.from_str("50.00"), Decimal("27.5")),
            ("utility", Money.from_str("35.00"), Decimal("19.2")),
            ("fitness", Money.from_str("29.99"), Decimal("16.5")),
        ])
        self.assertEqual(self.view.categories_total, Money.from_str("181.98"))

    def test_the_month_is_the_month_of_today(self):
        self.assertEqual(self.view.month.start, date(2026, 11, 1))
        self.assertEqual(self.view.month.end, date(2026, 12, 1))

    def test_the_pay_window_is_the_current_one_with_overdue_carried_in(self):
        card = self.view.pay_window

        self.assertEqual(card.first_day, date(2026, 11, 10))
        self.assertEqual(card.last_day, date(2026, 11, 23))
        self.assertEqual(card.window.income, Money.from_str("1200.00"))
        # Dentist 50.00 + Gym 29.99 inside, plus the NJCLASS 66.99 carried in.
        self.assertEqual(card.window.expenses_total, Money.from_str("146.98"))
        self.assertEqual(card.window.overdue_total, Money.from_str("66.99"))


class TestWithoutAPayWindow(unittest.TestCase):
    def view(self, paychecks):
        return dashboard_view([_create_expense()], paychecks, TODAY)

    def test_no_paychecks_says_to_add_one(self):
        card = self.view([]).pay_window

        self.assertIsNone(card.window)
        self.assertIn("No paychecks entered yet", card.message)

    def test_before_the_first_paycheck_it_says_when_it_arrives(self):
        card = self.view([_paycheck(date(2026, 12, 1))]).pay_window

        self.assertIn("Your first paycheck is on 12/01/26", card.message)

    def test_a_stale_paycheck_asks_for_the_next_one(self):
        card = self.view([_paycheck(date(2026, 10, 1))]).pay_window

        self.assertIn("No paycheck covers today. The latest was on 10/01/26", card.message)

    def test_nothing_is_flagged_as_in_the_window(self):
        view = self.view([])

        self.assertFalse(any(row.in_window for row in view.upcoming))


class TestEmptyAndEdgeCases(unittest.TestCase):
    def test_with_no_expenses_everything_is_empty(self):
        view = dashboard_view([], [], TODAY)

        self.assertEqual(view.upcoming, [])
        self.assertEqual(view.categories, [])
        self.assertEqual(view.upcoming_total, Money.zero())
        self.assertEqual((view.overdue_count, view.untracked_count), (0, 0))

    def test_tracked_expenses_are_not_counted_as_untracked(self):
        tracked = _create_expense(start_date=date(2026, 1, 7), paid_through=date(2026, 11, 7))

        self.assertEqual(dashboard_view([tracked], [], TODAY).untracked_count, 0)

    def test_an_ended_expense_is_neither_listed_nor_untracked(self):
        ended = _create_expense(start_date=date(2026, 1, 7), end_date=date(2026, 3, 7))

        view = dashboard_view([ended], [], TODAY)

        self.assertEqual(view.upcoming, [])
        self.assertEqual(view.untracked_count, 0)

    def test_the_month_follows_the_date(self):
        view = dashboard_view([], [], date(2026, 12, 31))

        self.assertEqual(view.month.start, date(2026, 12, 1))


if __name__ == "__main__":
    unittest.main()
