import re
import unittest
from datetime import date

from budget_planner.domain.money import Money
from budget_planner.web.expenses import expenses_view

from tests.helpers import _create_expense
from tests.web.helpers import EXPENSES, WebTestCase, table_rows, visible_text

TODAY = date(2026, 11, 13)


def merchants(html, table="expenses-1"):
    return [r["cells"][1] for r in table_rows(html, table)[1:]]


class TestSortingTheTable(WebTestCase):
    def listed(self, query=""):
        _, html = self.get_page("/expenses" + query)
        return merchants(html)

    def test_by_default_merchants_are_in_alphabetical_order(self):
        self.assertEqual(self.listed(), ["Dentist", "Gym", "NJCLASS", "Phone Co"])

    def test_sorting_by_next_due_puts_the_soonest_first_with_overdue_on_top(self):
        self.assertEqual(self.listed("?sort=next"), ["NJCLASS", "Dentist", "Gym", "Phone Co"])
        self.assertEqual(self.listed("?sort=next&dir=desc"), ["Phone Co", "Gym", "Dentist", "NJCLASS"])

    def test_sorting_by_merchant_in_both_directions(self):
        self.assertEqual(self.listed("?sort=merchant"), ["Dentist", "Gym", "NJCLASS", "Phone Co"])
        self.assertEqual(self.listed("?sort=merchant&dir=desc"), ["Phone Co", "NJCLASS", "Gym", "Dentist"])

    def test_sorting_by_amount_is_numeric(self):
        self.assertEqual(self.listed("?sort=amount"), ["Gym", "Phone Co", "Dentist", "NJCLASS"])
        self.assertEqual(self.listed("?sort=amount&dir=desc"), ["NJCLASS", "Dentist", "Phone Co", "Gym"])

    def test_sorting_by_category(self):
        self.assertEqual(self.listed("?sort=category"), ["Gym", "Dentist", "NJCLASS", "Phone Co"])

    def test_sorting_by_first_due_date(self):
        self.assertEqual(self.listed("?sort=first"), ["Phone Co", "Dentist", "Gym", "NJCLASS"])

    def test_an_unknown_sort_or_direction_falls_back_to_the_default(self):
        self.assertEqual(self.listed("?sort=nonsense"), self.listed())
        self.assertEqual(self.listed("?sort=merchant&dir=sideways"), self.listed("?sort=merchant"))

    def test_the_sorted_header_says_so_and_its_link_flips_the_direction(self):
        _, html = self.get_page("/expenses?sort=amount")

        self.assertIn('aria-sort="ascending"', html)
        self.assertRegex(html, r'href="/expenses\?sort=amount&amp;dir=desc"[^>]*>Amount')

    def test_a_header_that_is_not_sorted_sorts_ascending_when_clicked(self):
        _, html = self.get_page("/expenses?sort=amount")

        self.assertRegex(html, r'href="/expenses\?sort=next&amp;dir=asc"[^>]*>Next due')

    def test_clicking_the_default_column_back_to_ascending_returns_to_the_plain_address(self):
        _, html = self.get_page("/expenses?sort=merchant&dir=desc")

        self.assertRegex(html, r'href="/expenses"[^>]*>Merchant')

    def test_with_no_sort_chosen_the_merchant_header_is_marked_as_the_sorted_one(self):
        _, html = self.get_page("/expenses")

        self.assertRegex(html, r'aria-sort="ascending"[^>]*>\s*<a class="sort-link" href="/expenses\?sort=merchant&amp;dir=desc"[^>]*>Merchant')

    def test_the_sort_is_kept_when_grouping_or_switching_sides(self):
        _, html = self.get_page("/expenses?sort=amount&dir=desc")

        self.assertIn("/expenses?group=category&amp;sort=amount&amp;dir=desc", html)
        self.assertIn("/expenses?finished=1&amp;sort=amount&amp;dir=desc", html)

    def test_every_sortable_column_has_a_header_link(self):
        _, html = self.get_page("/expenses")

        for label in ("Merchant", "Category", "Card", "Amount", "Repeats", "First due", "Last due", "Next due", "Paid through"):
            with self.subTest(label=label):
                self.assertRegex(html, rf'class="sort-link"[^>]*>{label}<')


class TestSortingRows(unittest.TestCase):
    def view(self, expenses, **kwargs):
        return expenses_view(expenses, [], TODAY, **kwargs)

    def names(self, view):
        return [r.expense.merchant for g in view.groups for r in g.rows]

    def test_rows_with_no_value_for_the_column_come_last_in_either_direction(self):
        ends = _create_expense(merchant="Ends", start_date=date(2026, 1, 1), end_date=date(2027, 1, 1))
        forever = _create_expense(merchant="Forever", start_date=date(2026, 1, 1))
        later = _create_expense(merchant="Later", start_date=date(2026, 1, 1), end_date=date(2028, 1, 1))

        up = self.view([forever, later, ends], sort="last")
        down = self.view([forever, later, ends], sort="last", direction="desc")

        self.assertEqual(self.names(up), ["Ends", "Later", "Forever"])
        self.assertEqual(self.names(down), ["Later", "Ends", "Forever"])

    def test_ties_are_broken_by_merchant_name(self):
        b = _create_expense(merchant="Bee", category="x")
        a = _create_expense(merchant="Ant", category="x")

        self.assertEqual(self.names(self.view([b, a], sort="category")), ["Ant", "Bee"])

    def test_sorting_applies_inside_each_group(self):
        cheap_a = _create_expense(merchant="A", category="one", amount=Money.from_str("1.00"))
        dear_a = _create_expense(merchant="B", category="one", amount=Money.from_str("9.00"))
        cheap_b = _create_expense(merchant="C", category="two", amount=Money.from_str("2.00"))

        view = self.view([dear_a, cheap_b, cheap_a], grouping="category", sort="amount")

        self.assertEqual([[r.expense.merchant for r in g.rows] for g in view.groups], [["A", "B"], ["C"]])

    def test_repeats_sorts_by_how_often_not_alphabetically(self):
        from budget_planner.domain.payment_frequency import PaymentFrequency as F
        yearly = _create_expense(merchant="Y", frequency=F.YEARLY)
        daily = _create_expense(merchant="D", frequency=F.DAILY)
        monthly = _create_expense(merchant="M", frequency=F.MONTHLY)

        self.assertEqual(self.names(self.view([yearly, monthly, daily], sort="repeats")), ["D", "M", "Y"])


class TestGroupByMerchant(WebTestCase):
    expenses = EXPENSES + "55555555-5555-4555-8555-555555555555,2026-02-10,,monthly,health,Dentist,Cleaning,20.00,,\n"

    def test_it_is_one_of_the_group_by_choices(self):
        _, html = self.get_page("/expenses")

        self.assertIn("group=merchant", html)

    def test_expenses_of_one_merchant_share_a_card_titled_with_its_name(self):
        _, html = self.get_page("/expenses?group=merchant")

        titles = re.findall(r"<h2>([^<]+)</h2>", html)
        self.assertEqual(titles, ["Dentist", "Gym", "NJCLASS", "Phone Co"])
        self.assertEqual(len(merchants(html, "expenses-1")), 2)       # both Dentist expenses together

    def test_the_merchant_column_stays_so_a_row_can_still_be_edited_or_opened(self):
        _, html = self.get_page("/expenses?group=merchant")

        self.assertIn("icon-link", html)

    def test_an_unknown_group_still_falls_back_to_no_grouping(self):
        _, html = self.get_page("/expenses?group=nonsense")

        self.assertNotIn("<h2>", html)
