import unittest
from datetime import date

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.web.expenses import expenses_view
from tests.helpers import _create_expense
from tests.web.helpers import EXPENSES, WebTestCase, table_rows, visible_text

# Today is 2026-11-13.
TODAY = date(2026, 11, 13)
LATER = "88888888-8888-4888-8888-888888888888"
ENDED = "99999999-9999-4999-8999-999999999999"
EXTRA = (
    f"{LATER},2027-02-01,,monthly,gym,Future Club,,40.00,,\n"
    f"{ENDED},2026-06-01,2026-09-30,monthly,school,Old Course,,15.00,,\n"
)


def _checks(*days):
    return [Paycheck(source="Acme", check_date=day, amount=Money.from_str("100")) for day in days]


class TestStartsLaterRows(unittest.TestCase):
    def names(self, view):
        return [r.expense.merchant for g in view.groups for r in g.rows]

    def test_an_expense_that_starts_after_this_pay_cycle_is_not_active(self):
        later = _create_expense(merchant="Later", start_date=date(2027, 2, 1), end_date=None)

        self.assertEqual(self.names(expenses_view([later], [], TODAY)), [])
        self.assertEqual(self.names(expenses_view([later], [], TODAY, inactive=True)), ["Later"])

    def test_an_expense_that_starts_today_is_active(self):
        now = _create_expense(merchant="Now", start_date=TODAY, end_date=None)

        self.assertEqual(self.names(expenses_view([now], [], TODAY)), ["Now"])

    def test_a_bill_first_due_later_in_this_pay_cycle_is_active(self):
        soon = _create_expense(merchant="Soon", start_date=date(2026, 11, 23), end_date=None)

        view = expenses_view([soon], [], TODAY, paychecks=_checks(date(2026, 11, 10), date(2026, 11, 24)))

        self.assertEqual(self.names(view), ["Soon"])

    def test_a_bill_first_due_on_the_next_check_date_belongs_to_the_next_cycle(self):
        next_cycle = _create_expense(merchant="Next", start_date=date(2026, 11, 24), end_date=None)

        view = expenses_view([next_cycle], [], TODAY, paychecks=_checks(date(2026, 11, 10), date(2026, 11, 24)))

        self.assertEqual(self.names(view), [])

    def test_without_a_current_pay_cycle_a_month_ahead_counts_as_active(self):
        inside = _create_expense(merchant="Inside", start_date=date(2026, 12, 12), end_date=None)
        outside = _create_expense(merchant="Outside", start_date=date(2026, 12, 13), end_date=None)

        self.assertEqual(self.names(expenses_view([inside, outside], [], TODAY)), ["Inside"])

    def test_the_row_counts_the_days_until_it_starts(self):
        later = _create_expense(start_date=date(2027, 1, 1), end_date=None)

        view = expenses_view([later], [], TODAY, inactive=True)

        self.assertEqual(view.groups[0].rows[0].starts_in, 49)

    def test_the_inactive_side_lists_what_starts_later_before_what_is_finished(self):
        later = _create_expense(merchant="Later", start_date=date(2027, 1, 1), end_date=None)
        ended = _create_expense(merchant="Old", start_date=date(2026, 1, 7), end_date=date(2026, 3, 7))

        view = expenses_view([ended, later], [], TODAY, inactive=True)

        self.assertEqual([g.title for g in view.groups], ["Starts Later (1)", "Finished (1)"])
        self.assertEqual(view.inactive_count, 2)

    def test_grouping_keeps_the_two_sections_apart(self):
        later = _create_expense(category="gym", start_date=date(2027, 1, 1), end_date=None)
        ended = _create_expense(category="gym", start_date=date(2026, 1, 7), end_date=date(2026, 3, 7))

        view = expenses_view([ended, later], [], TODAY, grouping="category", inactive=True)

        self.assertEqual([g.title for g in view.groups], ["Starts Later · gym", "Finished · gym"])


class TestInactivePage(WebTestCase):
    expenses = EXPENSES + EXTRA

    def test_a_future_expense_is_not_in_the_active_list(self):
        _, html = self.get_page("/expenses")

        self.assertNotIn("Future Club", visible_text(html))
        self.assertIn("Inactive (2)", visible_text(html))

    def test_the_starts_later_table_has_no_column_repeating_the_first_due_date(self):
        _, html = self.get_page("/expenses?inactive=1")
        header, row = table_rows(html, "expenses-1")
        headings = " ".join(header["cells"])

        self.assertNotIn("Next due", headings)
        self.assertNotIn("Starts", headings)
        self.assertEqual(len(header["cells"]), len(row["cells"]))
        self.assertEqual(" ".join(row["cells"]).count("02/01/27"), 1)

    def test_a_saved_cell_in_that_table_keeps_its_columns(self):
        _, html = self.get_page("/expenses?inactive=1")
        header = table_rows(html, "expenses-1")[0]

        _, row = self.post(f"/expenses/{LATER}/cell", {"field": "amount", "value": "41", "section": "later"})

        cells = table_rows(f'<table id="t">{row}</table>', "t")[0]["cells"]
        self.assertEqual(len(cells), len(header["cells"]))

    def test_the_inactive_side_shows_when_it_starts(self):
        _, html = self.get_page("/expenses?inactive=1")
        header, row = table_rows(html, "expenses-1")

        self.assertIn("First due", " ".join(header["cells"]))
        self.assertIn("in 80 days", " ".join(row["cells"]))
        self.assertIn("Old Course", " ".join(table_rows(html, "expenses-2")[1]["cells"]))
