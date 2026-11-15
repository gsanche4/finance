import re
import unittest


from tests.web.helpers import (
    DENTIST,
    EXPENSES_HEADER,
    GYM,
    LOAN,
    PHONE,
    WebTestCase,
    form_values,
    table_rows,
    visible_text,
)

TRAVEL = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
VALID = {
    "merchant": "Car wash", "description": "Weekly", "amount": "12.50",
    "category": "auto", "card_id": "", "frequency": "weekly",
    "start_date": "2026-11-02", "end_date": "",
}


class TestExpensesPage(WebTestCase):
    def setUp(self):
        super().setUp()
        self.response, self.html = self.get_page("/expenses")

    def test_it_loads(self):
        self.assertEqual(self.response.status_code, 200)
        self.assertIn("<h1>Expenses</h1>", self.html)

    def test_expenses_are_listed_alphabetically_by_merchant_to_start_with(self):
        rows = table_rows(self.html, "expenses-1")

        self.assertEqual(
            [r["cells"][1] for r in rows[1:]],
            ["Dentist", "Gym", "NJCLASS", "Phone Co"],
        )

    def test_each_row_shows_its_details(self):
        row = table_rows(self.html, "expenses-1")[1]["cells"]     # Dentist

        self.assertEqual(row[3], "Health")
        self.assertEqual(row[5], "$50.00")
        self.assertEqual(row[6], "Monthly")
        self.assertEqual(row[7], "01/15/26")        # first due date
        self.assertEqual(row[9], "11/15/26")        # next due

    def test_the_overdue_bill_is_marked(self):
        row = table_rows(self.html, "expenses-1")[3]                  # NJCLASS

        self.assertIn("overdue", row["class"])
        self.assertIn("OVERDUE", row["cells"][9])

    def test_it_shows_what_each_bill_has_been_paid_through_or_that_it_is_not_tracked(self):
        rows = table_rows(self.html, "expenses-1")

        self.assertEqual(rows[3]["cells"][10], "10/07/26")            # NJCLASS
        self.assertEqual(rows[1]["cells"][10], "not tracked")         # Dentist

    def test_each_merchant_links_to_its_edit_page(self):
        self.assertIn(f'href="/expenses/{DENTIST}"', self.html)

    def test_each_row_has_a_paid_button_and_an_icon_that_opens_the_full_form(self):
        paid_forms = [f for f in forms_of(self.html) if f["action"].endswith("/paid")]

        self.assertEqual(len(paid_forms), 4)
        self.assertIn(f'class="icon-link" title="Edit all details"', self.html)

    def test_the_paid_button_comes_back_to_this_same_page(self):
        _, html = self.get_page("/expenses?group=category")
        paid = [f for f in forms_of(html) if f["action"].endswith("/paid")][0]

        self.assertEqual(paid["hidden"]["next"], "/expenses?group=category")

    def test_it_offers_adding_an_expense(self):
        self.assertIn('href="/expenses/new"', self.html)

    def test_the_toolbar_offers_the_groupings_and_marks_the_current_one(self):
        _, html = self.get_page("/expenses?group=category")

        self.assertIn('aria-current="true"', html)
        self.assertIn("group=card", html)

    def test_grouping_by_category_gives_a_table_per_category(self):
        _, html = self.get_page("/expenses?group=category")

        headings = re.findall(r"<h2>([^<]+)</h2>", html)
        self.assertEqual(headings, ["Fitness", "Health", "Loan", "Utility"])

    def test_grouping_by_card_puts_expenses_without_a_card_together(self):
        _, html = self.get_page("/expenses?group=card")

        self.assertIn("<h2>(No Card)</h2>", html)

    def test_the_untracked_filter_shows_only_untracked_bills(self):
        _, html = self.get_page("/expenses?filter=untracked")

        names = [r["cells"][1] for r in table_rows(html, "expenses-1")[1:]]
        self.assertEqual(names, ["Dentist", "Gym", "Phone Co"])

    def test_the_toolbar_counts_untracked_bills_and_offers_to_track_them(self):
        self.assertIn("Not tracked (3)", visible_text(self.html))
        self.assertIn('data-action="start-tracking"', self.html)

    def test_when_every_bill_is_tracked_the_filter_says_so(self):
        self.client.post("/expenses/start-tracking", data={"csrf_token": self.token()})

        _, html = self.get_page("/expenses?filter=untracked")

        self.assertIn("Every bill is tracked.", html)

    def test_with_no_expenses_it_invites_you_to_add_one(self):
        self.expenses_path.write_text(EXPENSES_HEADER, encoding="utf-8")

        _, html = self.get_page("/expenses")

        self.assertIn("No expenses yet. Add your first one.", html)

    def test_an_ended_expense_says_ended_and_has_no_paid_button(self):
        self.expenses_path.write_text(
            EXPENSES_HEADER + f"{PHONE},2026-01-07,2026-03-07,monthly,utility,Old plan,,5.00,,\n",
            encoding="utf-8",
        )

        _, html = self.get_page("/expenses?finished=1")

        self.assertIn("ended", html)
        self.assertEqual([f for f in forms_of(html) if f["action"].endswith("/paid")], [])


def forms_of(html):
    from tests.web.helpers import forms
    return forms(html)


class TestAddExpense(WebTestCase):
    def test_the_form_opens_blank_with_monthly_chosen(self):
        response, html = self.get_page("/expenses/new")
        values = form_values(html)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(values["merchant"], "")
        self.assertEqual(values["frequency"], "monthly")

    def test_it_suggests_the_categories_you_already_use(self):
        _, html = self.get_page("/expenses/new")

        for category in ("fitness", "health", "loan", "utility"):
            self.assertIn(f'<option value="{category.title()}">', html)

    def test_it_offers_the_cards_and_no_card(self):
        self.cards_path.write_text(f"id,nickname\n{TRAVEL},Travel card\n", encoding="utf-8")

        _, html = self.get_page("/expenses/new")

        self.assertIn('<option value="" selected>(no card)</option>', html)
        self.assertIn(f'<option value="{TRAVEL}">Travel Card</option>', html)

    def test_it_offers_every_frequency_including_once(self):
        _, html = self.get_page("/expenses/new")

        for frequency in ("daily", "weekly", "monthly", "yearly", "once"):
            self.assertIn(f'<option value="{frequency}"', html)

    def test_a_valid_form_adds_the_expense_and_goes_to_the_list(self):
        response, _ = self.post("/expenses/new", VALID)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/expenses")
        added = self.load()[-1]
        self.assertEqual(added.merchant, "Car wash")

    def test_the_new_expense_is_tracked_from_today_without_flooding_you_with_overdue(self):
        self.post("/expenses/new", VALID)

        added = self.load()[-1]

        # Mondays from 11/2: 11/2 and 11/9 are before today (11/13) and count as paid.
        self.assertEqual(str(added.paid_through), "2026-11-09")

    def test_the_list_then_says_it_was_added(self):
        response, _ = self.post("/expenses/new", VALID)

        self.assertIn("Added Car wash (Weekly).", visible_text(self.follow(response)))

    def test_a_bad_form_shows_every_problem_beside_its_field_and_saves_nothing(self):
        before = self.expenses_path.read_text()

        response, html = self.post("/expenses/new", {**VALID, "amount": "abc", "merchant": "", "start_date": ""})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.expenses_path.read_text(), before)
        self.assertIn("Please fix 3 problems below.", visible_text(html))
        for name in ("amount", "merchant", "start_date"):
            note = re.search(rf'id="note-{name}"[^>]*>(.*?)</p>', html, re.S).group(1)
            with self.subTest(name=name):
                self.assertIn("Problem:", note)

    def test_what_you_typed_is_still_in_the_form(self):
        _, html = self.post("/expenses/new", {**VALID, "amount": "abc"})
        values = form_values(html)

        self.assertEqual(values["amount"], "abc")
        self.assertEqual(values["merchant"], "Car wash")
        self.assertEqual(values["frequency"], "weekly")

    def test_fields_without_a_problem_show_no_problem(self):
        _, html = self.post("/expenses/new", {**VALID, "amount": "abc"})

        note = re.search(r'id="note-merchant"[^>]*>(.*?)</p>', html, re.S).group(1)
        self.assertNotIn("Problem:", note)

    def test_an_end_date_before_the_start_date_is_explained(self):
        _, html = self.post("/expenses/new", {**VALID, "end_date": "2026-10-01"})

        self.assertIn("cannot be before start_date", visible_text(html))

    def test_a_card_that_does_not_exist_is_refused(self):
        response, html = self.post("/expenses/new", {**VALID, "card_id": TRAVEL})

        self.assertEqual(response.status_code, 400)
        self.assertIn("that card does not exist", html)

    def test_a_real_card_is_saved_on_the_expense(self):
        self.cards_path.write_text(f"id,nickname\n{TRAVEL},Travel card\n", encoding="utf-8")

        self.post("/expenses/new", {**VALID, "card_id": TRAVEL})

        self.assertEqual(str(self.load()[-1].card_id), TRAVEL)

    def test_other_expenses_are_kept(self):
        self.post("/expenses/new", VALID)

        merchants = [e.merchant for e in self.load()]
        self.assertEqual(merchants[:4], ["Phone Co", "Dentist", "Gym", "NJCLASS"])

    def test_text_that_looks_like_html_is_shown_as_text(self):
        response, _ = self.post("/expenses/new", {**VALID, "merchant": "<b>Bold</b>"})

        html = self.follow(response)

        self.assertIn("&lt;b&gt;Bold&lt;/b&gt;", html)
        self.assertNotIn("<b>Bold</b>", html)


class TestEditExpense(WebTestCase):
    def test_the_form_opens_filled_in(self):
        _, html = self.get_page(f"/expenses/{DENTIST}")
        values = form_values(html)

        self.assertEqual(values["merchant"], "Dentist")
        self.assertEqual(values["amount"], "50.00")
        self.assertEqual(values["category"], "Health")
        self.assertEqual(values["frequency"], "monthly")
        self.assertEqual(values["start_date"], "2026-01-15")

    def test_it_shows_the_paid_through_field_only_when_editing(self):
        _, editing = self.get_page(f"/expenses/{DENTIST}")
        _, adding = self.get_page("/expenses/new")

        self.assertIn("paid_through", form_values(editing))
        self.assertNotIn("paid_through", form_values(adding))

    def test_paying_is_done_through_the_paid_through_field_not_a_payments_card(self):
        _, html = self.get_page(f"/expenses/{DENTIST}")

        self.assertNotIn("Payments", visible_text(html))
        self.assertNotIn("Undo last payment", html)
        self.assertIn('name="paid_through"', html)

    def test_the_edit_page_still_offers_delete(self):
        _, html = self.get_page(f"/expenses/{DENTIST}")

        self.assertIn('id="delete-link"', html)

    def test_saving_changes_updates_the_expense_and_keeps_its_id(self):
        form = {**VALID, "merchant": "Dentist", "amount": "55.00", "category": "health",
                "frequency": "monthly", "start_date": "2026-01-15", "description": ""}

        response, _ = self.post(f"/expenses/{DENTIST}", form)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(str(self.saved(DENTIST).amount.amount), "55.00")

    def test_other_expenses_are_not_touched(self):
        before = self.saved(PHONE).amount
        form = {**VALID, "merchant": "Dentist", "start_date": "2026-01-15", "frequency": "monthly"}

        self.post(f"/expenses/{DENTIST}", form)

        self.assertEqual(self.saved(PHONE).amount, before)
        self.assertEqual(len(self.load()), 4)

    def test_paid_through_can_be_set_here(self):
        form = {**VALID, "merchant": "Dentist", "start_date": "2026-01-15",
                "frequency": "monthly", "paid_through": "2026-10-15"}

        self.post(f"/expenses/{DENTIST}", form)

        self.assertEqual(str(self.saved(DENTIST).paid_through), "2026-10-15")

    def test_a_bad_form_shows_problems_and_leaves_the_file_alone(self):
        before = self.expenses_path.read_text()

        response, html = self.post(f"/expenses/{DENTIST}", {**VALID, "amount": "1.999"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.expenses_path.read_text(), before)
        self.assertIn("at most 2 decimal places", html)

    def test_an_unknown_expense_is_a_404(self):
        response, _ = self.get_page("/expenses/99999999-9999-4999-8999-999999999999")

        self.assertEqual(response.status_code, 404)

    def test_an_address_that_is_not_an_id_is_a_404(self):
        self.assertEqual(self.client.get("/expenses/not-an-id").status_code, 404)

    def test_posting_to_an_unknown_expense_is_a_404(self):
        response, _ = self.post("/expenses/99999999-9999-4999-8999-999999999999", VALID)

        self.assertEqual(response.status_code, 404)


class TestDeleteExpense(WebTestCase):
    def test_it_asks_first(self):
        response, html = self.get_page(f"/expenses/{DENTIST}/delete")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Delete Dentist?", html)
        self.assertIn("This cannot be undone.", visible_text(html))
        self.assertEqual(len(self.load()), 4)

    def test_confirming_deletes_only_that_expense(self):
        response, _ = self.post(f"/expenses/{DENTIST}/delete")

        merchants = [e.merchant for e in self.load()]
        self.assertEqual(response.status_code, 302)
        self.assertEqual(merchants, ["Phone Co", "Gym", "NJCLASS"])

    def test_the_list_says_it_was_deleted(self):
        response, _ = self.post(f"/expenses/{DENTIST}/delete")

        self.assertIn("Deleted Dentist.", visible_text(self.follow(response)))

    def test_deleting_an_unknown_expense_is_a_404(self):
        response, _ = self.post("/expenses/99999999-9999-4999-8999-999999999999/delete")

        self.assertEqual(response.status_code, 404)

    def test_the_edit_page_links_to_the_delete_page(self):
        _, html = self.get_page(f"/expenses/{DENTIST}")

        self.assertIn(f'href="/expenses/{DENTIST}/delete"', html)


if __name__ == "__main__":
    unittest.main()
