import re
import unittest
from datetime import date
from uuid import UUID

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.storage.paycheck_csv import load_paychecks, paycheck_row_errors
from budget_planner.web.income import check_form, describe_errors, edit_cell, newest_first

from tests.web.helpers import WebTestCase, table_rows, visible_text

FIRST = "a1111111-0000-4000-8000-000000000001"     # 11/10, Acme, 1200
SECOND = "a1111111-0000-4000-8000-000000000002"    # 11/24, Acme, 1250
VALID = {"source": "Side gig", "check_date": "2026-11-17", "amount": "300.00"}


class TestPaycheckRowErrors(unittest.TestCase):
    ROW = {"id": FIRST, **VALID}

    def test_a_good_row_has_no_errors(self):
        self.assertEqual(paycheck_row_errors(self.ROW), {})

    def test_every_bad_field_is_reported_at_once(self):
        errors = paycheck_row_errors({"id": FIRST, "source": "", "check_date": "x", "amount": "abc"})

        self.assertEqual(set(errors), {"source", "check_date", "amount"})


class TestNewestFirst(unittest.TestCase):
    def test_latest_date_first_and_same_day_by_source(self):
        def check(source, day):
            return Paycheck(source=source, check_date=day, amount=Money.from_str("1.00"))
        a, b, c = check("b job", date(2026, 1, 2)), check("A job", date(2026, 1, 2)), check("x", date(2026, 3, 1))

        self.assertEqual(newest_first([a, b, c]), [c, b, a])


class TestCheckForm(unittest.TestCase):
    def test_a_good_form_makes_a_paycheck(self):
        paycheck, errors, _ = check_form(VALID)

        self.assertEqual(errors, {})
        self.assertEqual((paycheck.source, paycheck.check_date, str(paycheck.amount.amount)),
                         ("Side gig", date(2026, 11, 17), "300.00"))

    def test_an_amount_of_zero_or_less_is_refused_on_the_amount_field(self):
        for amount in ("0", "0.00", "-5"):
            with self.subTest(amount=amount):
                paycheck, errors, _ = check_form({**VALID, "amount": amount})

                self.assertIsNone(paycheck)
                self.assertEqual(list(errors), ["amount"])

    def test_the_id_is_kept_when_editing(self):
        paycheck, _, _ = check_form(VALID, UUID(FIRST))

        self.assertEqual(paycheck.id, UUID(FIRST))

    def test_the_values_come_back_trimmed_for_showing_again(self):
        _, _, values = check_form({**VALID, "source": "  Side gig  ", "amount": "abc"})

        self.assertEqual(values["source"], "Side gig")


class TestEditCellFunction(unittest.TestCase):
    PAYCHECK = Paycheck(
        id=UUID(FIRST), source="Acme", check_date=date(2026, 11, 10), amount=Money.from_str("1200.00")
    )

    def test_a_valid_value_gives_the_changed_paycheck_with_the_same_id(self):
        updated, problem = edit_cell(self.PAYCHECK, "amount", "1300.00")

        self.assertEqual(problem, "")
        self.assertEqual((updated.id, str(updated.amount.amount)), (UUID(FIRST), "1300.00"))
        self.assertEqual((updated.source, updated.check_date), ("Acme", date(2026, 11, 10)))

    def test_a_bad_value_gives_the_problem_and_no_paycheck(self):
        for field, value in (("amount", "0"), ("amount", "abc"), ("check_date", "x"), ("source", " ")):
            with self.subTest(field=field, value=value):
                updated, problem = edit_cell(self.PAYCHECK, field, value)
                self.assertIsNone(updated)
                self.assertTrue(problem)

    def test_a_column_that_is_not_editable_is_refused(self):
        updated, problem = edit_cell(self.PAYCHECK, "id", "x")

        self.assertIsNone(updated)
        self.assertIn("cannot be edited", problem)

    def test_problems_are_named_by_column(self):
        self.assertEqual(
            describe_errors({"check_date": "bad", "amount": "bad"}),
            "Check date: bad; Take home: bad",
        )


class TestIncomePage(WebTestCase):
    def test_it_lists_paychecks_newest_first_and_is_in_the_menu(self):
        response, html = self.get_page("/income")

        rows = table_rows(html, "income-table")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([r["cells"][1:3] + r["cells"][-1:] for r in rows[1:]],
                         [["11/24/26", "Acme", "$1,250.00"], ["11/10/26", "Acme", "$1,200.00"]])
        self.assertIn('href="/income"', html)

    def test_there_is_an_add_button_and_no_add_form_or_edit_link(self):
        _, html = self.get_page("/income")

        self.assertIn('id="add-paycheck"', html)
        self.assertNotIn("/income/new", html)
        self.assertNotIn(f'href="/income/{FIRST}"', html)
        self.assertNotIn('data-action="delete-paycheck"', html)

    def test_cells_are_editable_in_place_and_rows_can_be_ticked(self):
        _, html = self.get_page("/income")

        for field in ("check_date", "source", "amount"):
            self.assertIn(f'data-field="{field}"', html)
        self.assertIn(f'name="ids" value="{FIRST}" form="bulk-form"', html)
        self.assertIn('src="/static/income.js"', html)

    def test_it_says_when_there_are_none(self):
        self.paychecks_path.write_text("id,source,check_date,amount\n", encoding="utf-8")

        _, html = self.get_page("/income")

        self.assertIn("No paychecks yet", html)
        self.assertIn('id="add-paycheck"', html)
        self.assertNotIn('id="income-empty" hidden', html)


class TestAddingARow(WebTestCase):
    def test_a_complete_row_is_saved_and_the_next_page_confirms_it(self):
        response, text = self.post("/income/add", VALID)

        self.assertEqual(response.status_code, 200)
        saved = [p for p in load_paychecks(self.paychecks_path) if p.source == "Side gig"]
        self.assertEqual(text, str(saved[0].id))
        self.assertIn("Added paycheck: Side gig on 11/17/26.", visible_text(self.get_page("/income")[1]))

    def test_a_second_paycheck_on_the_same_day_adds_to_the_dashboard_income(self):
        self.post("/income/add", {**VALID, "check_date": "2026-11-10", "amount": "100.00"})

        _, html = self.get_page("/")

        self.assertIn("$1,300.00", visible_text(html))

    def test_each_of_the_three_fields_is_required(self):
        for missing in ("source", "check_date", "amount"):
            before = self.paychecks_path.read_text()
            with self.subTest(missing=missing):
                response, text = self.post("/income/add", {**VALID, missing: ""})

                self.assertEqual(response.status_code, 400)
                self.assertIn({"source": "Source", "check_date": "Check date", "amount": "Take home"}[missing], text)
                self.assertEqual(self.paychecks_path.read_text(), before)

    def test_every_mistake_is_named_and_nothing_is_saved(self):
        before = self.paychecks_path.read_text()

        response, text = self.post("/income/add", {"source": "", "check_date": "x", "amount": "0"})

        self.assertEqual(response.status_code, 400)
        for label in ("Source", "Check date", "Take home"):
            self.assertIn(label, text)
        self.assertEqual(self.paychecks_path.read_text(), before)

    def test_it_needs_the_token(self):
        self.assertEqual(self.client.post("/income/add", data=VALID).status_code, 403)

    def test_the_old_add_and_edit_pages_are_gone(self):
        self.assertEqual(self.get_page("/income/new")[0].status_code, 404)
        self.assertEqual(self.get_page(f"/income/{FIRST}")[0].status_code, 404)


class TestEditingACell(WebTestCase):
    def cell(self, paycheck_id, field, value):
        return self.post(f"/income/{paycheck_id}/cell", {"field": field, "value": value})

    def test_a_valid_edit_is_saved_and_the_new_row_comes_back(self):
        response, html = self.cell(FIRST, "amount", "1300.00")

        self.assertEqual(response.status_code, 200)
        self.assertIn("$1,300.00", html)
        by_id = {str(p.id): p for p in load_paychecks(self.paychecks_path)}
        self.assertEqual(str(by_id[FIRST].amount.amount), "1300.00")
        self.assertEqual(str(by_id[SECOND].amount.amount), "1250.00")

    def test_the_other_fields_can_be_edited_too(self):
        self.cell(FIRST, "source", "Other job")
        self.cell(FIRST, "check_date", "2026-11-12")

        saved = next(p for p in load_paychecks(self.paychecks_path) if str(p.id) == FIRST)
        self.assertEqual((saved.source, saved.check_date), ("Other job", date(2026, 11, 12)))

    def test_a_bad_value_is_refused_with_the_reason_and_changes_nothing(self):
        before = self.paychecks_path.read_text()

        for field, value in (("amount", "-1"), ("amount", "abc"), ("check_date", "x"), ("source", "")):
            with self.subTest(field=field, value=value):
                response, text = self.cell(FIRST, field, value)
                self.assertEqual(response.status_code, 400)
                self.assertTrue(text)
        self.assertEqual(self.paychecks_path.read_text(), before)

    def test_a_field_that_is_not_a_column_is_refused(self):
        response, _ = self.cell(FIRST, "id", "x")

        self.assertEqual(response.status_code, 400)

    def test_an_unknown_paycheck_is_a_404(self):
        response, _ = self.cell("99999999-9999-4999-8999-999999999999", "amount", "1.00")

        self.assertEqual(response.status_code, 404)

    def test_it_needs_the_token(self):
        response = self.client.post(f"/income/{FIRST}/cell", data={"field": "amount", "value": "1"})

        self.assertEqual(response.status_code, 403)


class TestDeletingPaychecks(WebTestCase):
    def test_it_lists_what_will_be_deleted_and_deletes_nothing_yet(self):
        response, html = self.get_page(f"/income/delete?ids={FIRST}&ids={SECOND}")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Delete 2 Paychecks?", visible_text(html))
        self.assertEqual(len(load_paychecks(self.paychecks_path)), 2)

    def test_confirming_deletes_only_the_chosen_ones(self):
        response, _ = self.post("/income/delete", {"ids": [FIRST]})

        self.assertEqual([str(p.id) for p in load_paychecks(self.paychecks_path)], [SECOND])
        self.assertIn("Deleted 1 paycheck.", visible_text(self.follow(response)))

    def test_nothing_ticked_goes_back_with_a_notice(self):
        response, _ = self.post("/income/delete", {})

        self.assertEqual(response.status_code, 302)
        self.assertIn("Select at least one paycheck", visible_text(self.follow(response)))
        self.assertEqual(len(load_paychecks(self.paychecks_path)), 2)

    def test_it_needs_the_token_and_a_link_deletes_nothing(self):
        self.assertEqual(self.client.post("/income/delete", data={"ids": FIRST}).status_code, 403)
        self.get_page(f"/income/delete?ids={FIRST}")

        self.assertEqual(len(load_paychecks(self.paychecks_path)), 2)


if __name__ == "__main__":
    unittest.main()
