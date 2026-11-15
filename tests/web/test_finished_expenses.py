from tests.web.helpers import EXPENSES, WebTestCase, table_rows, visible_text

PAID_ONCE = "55555555-5555-4555-8555-555555555555"
ENDED_UNTRACKED = "66666666-6666-4666-8666-666666666666"
ENDED_UNPAID = "77777777-7777-4777-8777-777777777777"

# Today is 2026-11-13.
FINISHED_EXTRA = (
    # one bill on 10/01, confirmed as paid
    f"{PAID_ONCE},2026-10-01,,once,gift,Florist,,20.00,,2026-10-01\n"
    # ended on 09/30 and never tracked: nothing is due, nothing is overdue
    f"{ENDED_UNTRACKED},2026-06-01,2026-09-30,monthly,school,Old Course,,15.00,,\n"
    # ended on 09/15 but the 08/15 and 09/15 bills were never confirmed: still owed
    f"{ENDED_UNPAID},2026-06-15,2026-09-15,monthly,loan,Unpaid Plan,,12.00,,2026-07-15\n"
)


def merchants_listed(html):
    return [r["cells"][1] for r in table_rows(html, "expenses-1")[1:]]


class TestFinishedExpenses(WebTestCase):
    expenses = EXPENSES + FINISHED_EXTRA

    def test_a_paid_or_ended_expense_with_no_bills_left_is_not_in_the_active_list(self):
        _, html = self.get_page("/expenses")
        text = visible_text(html)

        self.assertNotIn("Florist", text)
        self.assertNotIn("Old Course", text)
        self.assertIn("Phone Co", text)

    def test_an_ended_expense_that_still_has_unpaid_bills_stays_visible_as_overdue(self):
        _, html = self.get_page("/expenses")

        self.assertIn("Unpaid Plan", visible_text(html))

    def test_a_switch_beside_the_grouping_always_shows_how_many_are_finished(self):
        _, html = self.get_page("/expenses")
        text = visible_text(html)

        self.assertIn("Active", text)
        self.assertIn("Finished (2)", text)
        self.assertIn('id="finished-toggle"', html)

    def test_the_finished_switch_shows_only_the_finished_expenses(self):
        _, html = self.get_page("/expenses?finished=1")
        text = visible_text(html)

        self.assertCountEqual(merchants_listed(html), ["Florist", "Old Course"])
        for active in ("Phone Co", "Dentist", "Gym", "Unpaid Plan"):
            self.assertNotIn(active, text)

    def test_the_switch_marks_which_side_is_open(self):
        _, active = self.get_page("/expenses")
        _, finished = self.get_page("/expenses?finished=1")

        self.assertRegex(active, r'class="chip active" id="active-toggle"')
        self.assertRegex(finished, r'class="chip active" id="finished-toggle"')

    def test_with_nothing_finished_the_switch_says_so(self):
        self.expenses_path.write_text(EXPENSES, encoding="utf-8")

        _, html = self.get_page("/expenses?finished=1")

        self.assertIn("Finished (0)", visible_text(html))
        self.assertIn("No finished expenses.", visible_text(html))

    def test_grouping_keeps_the_side_you_are_on(self):
        _, html = self.get_page("/expenses?finished=1")

        self.assertIn("group=category&amp;finished=1", html)

    def test_finished_expenses_can_still_be_selected_for_deleting(self):
        _, html = self.get_page("/expenses?finished=1")

        self.assertIn(f'value="{PAID_ONCE}"', html)

    def test_the_dashboard_never_lists_them(self):
        _, html = self.get_page("/")

        self.assertNotIn("Florist", visible_text(html))
        self.assertNotIn("Old Course", visible_text(html))
