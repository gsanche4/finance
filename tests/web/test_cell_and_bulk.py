import re
import unittest
from dataclasses import replace
from datetime import date
from uuid import UUID, uuid4

from budget_planner.domain.card import Card
from budget_planner.web.expenses import bulk_change, edit_cell
from budget_planner.storage.merchant_csv import load_merchants, update_merchant

from tests.helpers import _create_expense
from tests.web.helpers import DENTIST, GYM, LOAN, PHONE, WebTestCase, forms, table_rows, visible_text

TRAVEL = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
HOME = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
CARDS = [Card(nickname="Travel card", id=UUID(TRAVEL)), Card(nickname="Home card", id=UUID(HOME))]


class TestEditCell(unittest.TestCase):
    def setUp(self):
        self.expense = _create_expense(merchant="Old", icon="11111111-1111-4111-8111-111111111111.png")

    def test_a_valid_value_changes_just_that_field(self):
        updated, problem = edit_cell(self.expense, "merchant", "New", CARDS)

        self.assertEqual(problem, "")
        self.assertEqual(updated.merchant, "New")
        self.assertEqual(updated.amount, self.expense.amount)
        self.assertEqual(updated.id, self.expense.id)

    def test_the_icon_survives_a_cell_edit(self):
        updated, _ = edit_cell(self.expense, "category", "Food", CARDS)

        self.assertEqual(updated.icon, self.expense.icon)

    def test_the_merchant_link_survives_editing_another_field(self):
        linked = replace(self.expense, merchant_id=uuid4())

        updated, _ = edit_cell(linked, "category", "New", CARDS)

        self.assertEqual(updated.merchant_id, linked.merchant_id)

    def test_the_merchant_link_survives_the_same_name_in_another_case(self):
        linked = replace(self.expense, merchant_id=uuid4())

        updated, _ = edit_cell(linked, "merchant", "OLD", CARDS)

        self.assertEqual(updated.merchant_id, linked.merchant_id)

    def test_a_different_merchant_name_drops_the_link_so_it_is_found_or_created(self):
        linked = replace(self.expense, merchant_id=uuid4())

        updated, _ = edit_cell(linked, "merchant", "Somewhere else", CARDS)

        self.assertIsNone(updated.merchant_id)

    def test_a_bad_value_is_refused_with_its_own_message(self):
        updated, problem = edit_cell(self.expense, "amount", "abc", CARDS)

        self.assertIsNone(updated)
        self.assertIn("amount", problem.lower())

    def test_a_blank_merchant_is_refused(self):
        self.assertIsNone(edit_cell(self.expense, "merchant", "  ", CARDS)[0])

    def test_a_blank_description_is_allowed(self):
        updated, _ = edit_cell(self.expense, "description", "", CARDS)

        self.assertIsNone(updated.description)

    def test_a_card_that_does_not_exist_is_refused(self):
        updated, problem = edit_cell(self.expense, "card_id", HOME[:-1] + "9", CARDS)

        self.assertIsNone(updated)
        self.assertEqual(problem, "that card does not exist")

    def test_a_card_can_be_set_and_cleared(self):
        with_card, _ = edit_cell(self.expense, "card_id", TRAVEL, CARDS)
        without, _ = edit_cell(with_card, "card_id", "", CARDS)

        self.assertEqual(str(with_card.card_id), TRAVEL)
        self.assertIsNone(without.card_id)

    def test_an_end_date_before_the_start_is_refused(self):
        updated, problem = edit_cell(self.expense, "end_date", "2000-01-01", CARDS)

        self.assertIsNone(updated)
        self.assertIn("before", problem)

    def test_a_field_that_is_not_a_column_is_refused(self):
        for field in ("id", "icon", "nonsense", ""):
            with self.subTest(field=field):
                self.assertIsNone(edit_cell(self.expense, field, "x", CARDS)[0])

    def test_changing_how_often_it_repeats_works(self):
        updated, _ = edit_cell(self.expense, "frequency", "weekly", CARDS)

        self.assertEqual(updated.frequency.value, "weekly")

    def test_paid_through_can_be_cleared(self):
        tracked = replace(self.expense, paid_through=date(2024, 6, 1))

        updated, _ = edit_cell(tracked, "paid_through", "", CARDS)

        self.assertIsNone(updated.paid_through)


class TestBulkChange(unittest.TestCase):
    def setUp(self):
        self.a = _create_expense(merchant="A", category="Food")
        self.b = _create_expense(merchant="B", category="Fun", card_id=UUID(HOME))
        self.c = _create_expense(merchant="C", category="Fun")
        self.all = [self.a, self.b, self.c]

    def change(self, ids, **changes):
        return bulk_change(self.all, {e.id for e in ids}, changes, CARDS)

    def test_the_chosen_expenses_get_the_card_and_the_others_do_not(self):
        result, errors = self.change([self.a, self.b], card_id=TRAVEL)

        self.assertEqual(errors, {})
        self.assertEqual([str(e.card_id) for e in result[:2]], [TRAVEL, TRAVEL])
        self.assertIsNone(result[2].card_id)

    def test_a_blank_card_clears_the_card(self):
        result, _ = self.change([self.b], card_id="")

        self.assertIsNone(result[1].card_id)

    def test_fields_that_were_not_ticked_are_left_alone(self):
        result, _ = self.change([self.b], category="Treats")

        self.assertEqual(str(result[1].card_id), HOME)
        self.assertEqual(result[1].category, "Treats")
        self.assertEqual(result[1].amount, self.b.amount)

    def test_several_fields_change_together(self):
        result, _ = self.change(
            [self.a, self.c], amount="9.99", frequency="weekly", description="Bulk", merchant="Same"
        )

        for expense in (result[0], result[2]):
            self.assertEqual(str(expense.amount.amount), "9.99")
            self.assertEqual(expense.frequency.value, "weekly")
            self.assertEqual(expense.description, "Bulk")
            self.assertEqual(expense.merchant, "Same")

    def test_dates_can_be_changed_for_many(self):
        result, _ = self.change([self.a, self.b], start_date="2024-01-01", end_date="2030-01-01")

        self.assertEqual(result[1].end_date, date(2030, 1, 1))

    def test_each_expense_keeps_its_own_id_and_icon(self):
        icon = "11111111-1111-4111-8111-111111111111.png"
        self.all[0] = replace(self.a, icon=icon)

        result, _ = self.change([self.a], category="X")

        self.assertEqual(result[0].icon, icon)
        self.assertEqual(result[0].id, self.a.id)

    def test_the_order_and_count_are_kept(self):
        result, _ = self.change([self.c], card_id=TRAVEL)

        self.assertEqual([e.merchant for e in result], ["A", "B", "C"])

    def test_choosing_nothing_to_change_is_a_problem(self):
        result, errors = self.change([self.a])

        self.assertIsNone(result)
        self.assertIn("Tick at least one field", errors["form"])

    def test_a_bad_value_is_a_problem_for_its_field_and_nothing_is_applied(self):
        result, errors = self.change([self.a, self.b], category="Ok", amount="abc")

        self.assertIsNone(result)
        self.assertEqual(list(errors), ["amount"])
        self.assertEqual(self.a.category, "Food")

    def test_the_problem_names_the_expense_it_failed_for(self):
        _, errors = self.change([self.a], end_date="2000-01-01")

        self.assertIn("(for A)", errors["end_date"])

    def test_a_card_that_does_not_exist_is_a_problem(self):
        _, errors = self.change([self.a], card_id="dddddddd-dddd-4ddd-8ddd-dddddddddddd")

        self.assertIn("that card does not exist", errors["card_id"])

    def test_a_blank_merchant_is_refused(self):
        self.assertIsNone(self.change([self.a], merchant="")[0])

    def test_a_field_that_is_not_a_column_is_refused(self):
        self.assertIsNone(self.change([self.a], id="x")[0])


class TestCellRoute(WebTestCase):
    def cell(self, expense_id, field, value, **extra):
        return self.post(f"/expenses/{expense_id}/cell", {"field": field, "value": value, **extra})

    def test_a_valid_edit_is_saved_and_the_new_row_comes_back(self):
        response, html = self.cell(DENTIST, "amount", "55.00")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(str(self.saved(DENTIST).amount.amount), "55.00")
        self.assertIn("$55.00", html)
        self.assertTrue(html.lstrip().startswith("<tr"))

    def test_other_expenses_are_not_touched(self):
        before = self.saved(PHONE)

        self.cell(DENTIST, "merchant", "Dentist 2")

        self.assertEqual(self.saved(PHONE).merchant, before.merchant)
        self.assertEqual(len(self.load()), 4)

    def test_a_bad_edit_says_why_and_changes_nothing(self):
        before = self.expenses_path.read_text()

        response, text = self.cell(DENTIST, "amount", "abc")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.mimetype, "text/plain")
        self.assertTrue(text)
        self.assertEqual(self.expenses_path.read_text(), before)

    def test_changing_a_date_updates_the_next_due_shown_in_the_row(self):
        _, html = self.cell(DENTIST, "start_date", "2026-01-25")

        self.assertIn("11/25/26", visible_text(html))

    def test_the_returned_row_buttons_return_to_the_page_you_were_on(self):
        _, html = self.cell(DENTIST, "merchant", "X", next="/expenses?group=card")

        paid = [f for f in forms(html) if f["action"].endswith("/paid")][0]
        self.assertEqual(paid["hidden"]["next"], "/expenses?group=card")

    def test_a_next_address_on_another_site_is_ignored(self):
        _, html = self.cell(DENTIST, "merchant", "X", next="https://evil.example/")

        paid = [f for f in forms(html) if f["action"].endswith("/paid")][0]
        self.assertEqual(paid["hidden"]["next"], "/expenses")

    def test_text_that_looks_like_html_comes_back_as_text(self):
        _, html = self.cell(DENTIST, "merchant", "<img src=x onerror=alert(1)>")

        self.assertNotIn("<img src=x", html)
        self.assertIn("&lt;img", html)

    def test_it_needs_the_token(self):
        response = self.client.post(f"/expenses/{DENTIST}/cell", data={"field": "merchant", "value": "X"})

        self.assertEqual(response.status_code, 403)

    def test_an_unknown_expense_is_a_404(self):
        response, _ = self.cell("99999999-9999-4999-8999-999999999999", "merchant", "X")

        self.assertEqual(response.status_code, 404)

    def test_it_cannot_be_used_with_a_link(self):
        self.assertEqual(self.client.get(f"/expenses/{DENTIST}/cell").status_code, 405)

    def test_the_icon_is_kept_when_a_cell_is_edited(self):
        name = "11111111-1111-4111-8111-111111111111.png"
        merchant = next(m for m in load_merchants(self.merchants_path) if m.name == "Dentist")
        update_merchant(self.merchants_path, replace(merchant, icon=name))

        self.cell(DENTIST, "category", "Care")

        self.assertEqual(self.saved(DENTIST).icon, name)
        self.assertEqual(load_merchants(self.merchants_path)[1].icon, name)

    def test_typing_a_new_merchant_name_creates_that_merchant(self):
        self.cell(DENTIST, "merchant", "Brand New Dental")

        names = [m.name for m in load_merchants(self.merchants_path)]
        self.assertIn("Brand New Dental", names)
        self.assertEqual(self.saved(DENTIST).merchant, "Brand New Dental")

    def test_the_old_merchant_is_kept_for_its_other_expenses(self):
        self.cell(DENTIST, "merchant", "Brand New Dental")

        self.assertIn("Dentist", [m.name for m in load_merchants(self.merchants_path)])

    def test_typing_an_existing_merchants_name_reuses_it_in_any_case(self):
        gym = next(m for m in load_merchants(self.merchants_path) if m.name == "Gym")
        count = len(load_merchants(self.merchants_path))

        self.cell(DENTIST, "merchant", "gYM")

        self.assertEqual(self.saved(DENTIST).merchant_id, gym.id)
        self.assertEqual(len(load_merchants(self.merchants_path)), count)
        self.assertEqual(self.saved(DENTIST).merchant, "Gym")

    def test_moving_to_a_merchant_with_an_icon_shows_that_icon(self):
        name = "11111111-1111-4111-8111-111111111111.png"
        gym = next(m for m in load_merchants(self.merchants_path) if m.name == "Gym")
        update_merchant(self.merchants_path, replace(gym, icon=name))

        _, html = self.cell(DENTIST, "merchant", "Gym")

        self.assertIn(f"/icons/{name}", html)


class TestTableMarkup(WebTestCase):
    def setUp(self):
        super().setUp()
        _, self.html = self.get_page("/expenses")

    def test_every_editable_cell_says_what_it_edits_and_where_to_save(self):
        cells = re.findall(r'<td class="cell[^"]*"[^>]*data-field="(\w+)"', self.html)

        self.assertEqual(
            set(cells),
            {"merchant", "description", "category", "card_id", "amount", "frequency",
             "start_date", "end_date", "paid_through"},
        )

    def test_the_page_loads_its_script_from_this_site_only(self):
        self.assertIn('src="/static/expenses.js"', self.html)
        self.assertNotRegex(self.html, r"<script(?![^>]*src=)[^>]*>")

    def test_the_script_is_served(self):
        response = self.client.get("/static/expenses.js")
        self.addCleanup(response.close)

        self.assertEqual(response.status_code, 200)

    def test_the_editors_offer_the_cards_frequencies_and_categories(self):
        self.assertIn('<select hidden id="options-card">', self.html)
        self.assertIn('<option value="once">Once</option>', self.html)
        self.assertIn('<option value="utility">', self.html)

    def test_there_is_a_checkbox_for_each_row_wired_to_the_selection_form(self):
        boxes = re.findall(r'<input type="checkbox" name="ids" value="[^"]+" form="bulk-form"', self.html)

        self.assertEqual(len(boxes), 4)

    def test_the_page_tells_you_cells_can_be_clicked(self):
        self.assertIn("Click any cell to edit it", visible_text(self.html))


class TestBulkPages(WebTestCase):
    def setUp(self):
        super().setUp()
        self.cards_path.write_text(
            f"id,nickname\n{TRAVEL},Travel card\n{HOME},Home card\n", encoding="utf-8"
        )

    def ids(self, *ids):
        return "&".join(f"ids={i}" for i in ids)

    def apply(self, ids, ticked, **values):
        data = {"ids": ids, **{f"change_{f}": "1" for f in ticked}, **values}
        return self.post("/expenses/bulk", data)

    def test_it_lists_the_selected_expenses_and_offers_every_field(self):
        response, html = self.get_page(f"/expenses/bulk?{self.ids(DENTIST, GYM)}")

        self.assertEqual(response.status_code, 200)
        names = [r["cells"][0] for r in table_rows(html, "selected")[1:]]
        self.assertEqual(names, ["Dentist", "Gym"])
        self.assertIn("Change 2 expenses", html)
        for field in ("merchant", "description", "category", "card_id", "amount",
                      "frequency", "start_date", "end_date", "paid_through"):
            with self.subTest(field=field):
                self.assertIn(f'name="change_{field}"', html)
        self.assertIn(f'<option value="{TRAVEL}">Travel Card</option>', html)

    def test_with_nothing_selected_it_goes_back_with_a_message(self):
        response, _ = self.get_page("/expenses/bulk")

        self.assertEqual(response.status_code, 302)
        self.assertIn("Select at least one expense", visible_text(self.follow(response)))

    def test_ids_that_are_not_expenses_are_ignored(self):
        response, _ = self.get_page(f"/expenses/bulk?{self.ids('nonsense', '99999999-9999-4999-8999-999999999999')}")

        self.assertEqual(response.status_code, 302)

    def test_applying_a_card_changes_only_the_selected_expenses(self):
        response, _ = self.apply([DENTIST, GYM], ["card_id"], card_id=TRAVEL)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(str(self.saved(DENTIST).card_id), TRAVEL)
        self.assertEqual(str(self.saved(GYM).card_id), TRAVEL)
        self.assertIsNone(self.saved(PHONE).card_id)
        self.assertIsNone(self.saved(LOAN).card_id)

    def test_other_fields_are_not_touched_unless_ticked(self):
        self.apply([DENTIST], ["card_id"], card_id=TRAVEL, amount="1.00", category="zzz")

        self.assertEqual(str(self.saved(DENTIST).amount.amount), "50.00")
        self.assertEqual(self.saved(DENTIST).category, "health")

    def test_several_fields_can_be_changed_at_once(self):
        self.apply([DENTIST, GYM], ["amount", "category", "frequency"],
                   amount="12.00", category="care", frequency="weekly")

        for expense_id in (DENTIST, GYM):
            expense = self.saved(expense_id)
            self.assertEqual(
                (str(expense.amount.amount), expense.category, expense.frequency.value),
                ("12.00", "care", "weekly"),
            )

    def test_afterwards_the_list_says_what_was_changed(self):
        response, _ = self.apply([DENTIST, GYM], ["card_id", "category"], card_id=TRAVEL, category="x")

        self.assertIn("Changed 2 expenses: category, card.", visible_text(self.follow(response)))

    def test_a_single_expense_is_not_pluralised(self):
        response, _ = self.apply([DENTIST], ["category"], category="Care")

        self.assertIn("Changed 1 expense: category.", visible_text(self.follow(response)))

    def test_typing_a_value_without_ticking_it_changes_nothing_and_says_so(self):
        before = self.expenses_path.read_text()

        response, html = self.apply([DENTIST], [], amount="1.00")

        self.assertEqual(response.status_code, 400)
        self.assertIn("Tick at least one field", html)
        self.assertEqual(self.expenses_path.read_text(), before)

    def test_a_bad_value_shows_a_problem_by_its_field_and_changes_nothing(self):
        before = self.expenses_path.read_text()

        response, html = self.apply([DENTIST, GYM], ["amount", "category"], amount="abc", category="ok")

        self.assertEqual(response.status_code, 400)
        note = html.split('name="amount"')[1].split("</p>")[0]
        self.assertIn("Problem:", note)
        self.assertEqual(self.expenses_path.read_text(), before)

    def test_what_you_typed_and_ticked_is_still_there_after_a_problem(self):
        _, html = self.apply([DENTIST], ["amount", "category"], amount="abc", category="Care")
        tick = re.search(r'<input type="checkbox" name="change_amount"[^>]*>', html).group(0)

        self.assertIn("checked", tick)
        self.assertIn('value="abc"', html)

    def test_it_needs_the_token(self):
        response = self.client.post("/expenses/bulk", data={"ids": [DENTIST], "change_card_id": "1"})

        self.assertEqual(response.status_code, 403)

    def test_the_selection_form_on_the_list_leads_here(self):
        _, html = self.get_page("/expenses")

        self.assertIn('id="bulk-form" method="get" action="/expenses/bulk"', html)

    def test_the_apply_form_carries_the_selected_ids_and_the_token(self):
        _, html = self.get_page(f"/expenses/bulk?{self.ids(DENTIST, GYM)}")

        apply_form = [f for f in forms(html) if f["action"] == "/expenses/bulk"][0]
        self.assertIn("csrf_token", apply_form["hidden"])


class TestDeleteFromTheTable(WebTestCase):
    def test_each_row_has_a_delete_link_that_asks_first(self):
        _, html = self.get_page("/expenses")

        self.assertEqual(html.count('data-action="delete-row"'), 4)
        self.assertIn(f'href="/expenses/delete?ids={DENTIST}"', html)

    def test_the_toolbar_can_delete_the_ticked_rows(self):
        _, html = self.get_page("/expenses")

        self.assertIn('formaction="/expenses/delete"', html)

    def test_it_lists_what_will_be_deleted_and_deletes_nothing_yet(self):
        response, html = self.get_page(f"/expenses/delete?ids={DENTIST}&ids={GYM}")

        self.assertIn("Delete 2 expenses?", html)
        self.assertIn("This cannot be undone.", visible_text(html))
        self.assertEqual(len(self.load()), 4)

    def test_confirming_deletes_only_the_chosen_expenses(self):
        response, _ = self.post("/expenses/delete", {"ids": [DENTIST, GYM]})

        merchants = [e.merchant for e in self.load()]
        self.assertEqual(response.status_code, 302)
        self.assertEqual(merchants, ["Phone Co", "NJCLASS"])

    def test_the_list_says_how_many_were_deleted(self):
        response, _ = self.post("/expenses/delete", {"ids": [DENTIST]})

        self.assertIn("Deleted 1 expense.", visible_text(self.follow(response)))

    def test_nothing_selected_goes_back_with_a_message(self):
        response, _ = self.get_page("/expenses/delete")

        self.assertEqual(response.status_code, 302)

    def test_deleting_needs_the_token(self):
        response = self.client.post("/expenses/delete", data={"ids": [DENTIST]})

        self.assertEqual(response.status_code, 403)
        self.assertEqual(len(self.load()), 4)

    def test_it_cannot_be_done_with_a_link(self):
        self.client.get(f"/expenses/delete?ids={DENTIST}")

        self.assertEqual(len(self.load()), 4)

    def test_the_picture_stays_because_it_belongs_to_the_merchant(self):
        from budget_planner.web.icons import save_icon
        name = save_icon(self.directory / "icons", b"\x89PNG\r\n\x1a\n" + b"0" * 9, "png")
        merchant = next(m for m in load_merchants(self.merchants_path) if m.name == "Dentist")
        update_merchant(self.merchants_path, replace(merchant, icon=name))

        self.post("/expenses/delete", {"ids": [DENTIST]})

        self.assertTrue((self.directory / "icons" / name).exists())
        self.assertEqual(load_merchants(self.merchants_path)[1].icon, name)


class TestGroupedColumns(WebTestCase):
    def headers(self, query):
        _, html = self.get_page(f"/expenses{query}")
        return table_rows(html, "expenses-1")[0]["cells"], html

    def test_ungrouped_shows_both_category_and_card(self):
        headers, _ = self.headers("")

        self.assertIn("Category", headers)
        self.assertIn("Card", headers)

    def test_grouped_by_category_drops_the_category_column(self):
        headers, html = self.headers("?group=category")

        self.assertNotIn("Category", headers)
        self.assertIn("Card", headers)
        self.assertEqual(len(table_rows(html, "expenses-1")[1]["cells"]), len(headers))

    def test_grouped_by_card_drops_the_card_column(self):
        headers, html = self.headers("?group=card")

        self.assertNotIn("Card", headers)
        self.assertIn("Category", headers)
        self.assertEqual(len(table_rows(html, "expenses-1")[1]["cells"]), len(headers))

    def test_an_edited_row_keeps_the_same_columns_as_its_table(self):
        _, html = self.post(
            f"/expenses/{DENTIST}/cell", {"field": "amount", "value": "51.00", "group": "category"}
        )

        self.assertNotIn('data-field="category"', html)
        self.assertIn('data-field="card_id"', html)


if __name__ == "__main__":
    unittest.main()
