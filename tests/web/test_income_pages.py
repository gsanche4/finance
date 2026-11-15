import re
import unittest
from datetime import date
from uuid import UUID

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.storage.paycheck_csv import load_paychecks, paycheck_row_errors
from budget_planner.web.income import check_form, newest_first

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


class TestIncomePage(WebTestCase):
    def test_it_lists_paychecks_newest_first_and_is_in_the_menu(self):
        response, html = self.get_page("/income")

        rows = table_rows(html, "income-table")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([r["cells"][:3] for r in rows[1:]],
                         [["11/24/26", "Acme", "$1,250.00"], ["11/10/26", "Acme", "$1,200.00"]])
        self.assertIn('href="/income"', html)

    def test_it_says_when_there_are_none(self):
        self.paychecks_path.write_text("id,source,check_date,amount\n", encoding="utf-8")

        _, html = self.get_page("/income")

        self.assertIn("No paychecks yet", html)


class TestAddPaycheck(WebTestCase):
    def test_the_form_opens_blank(self):
        response, html = self.get_page("/income/new")

        self.assertEqual(response.status_code, 200)
        self.assertIn('type="date"', html)

    def test_a_valid_form_adds_it_and_confirms(self):
        response, _ = self.post("/income/new", VALID)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(load_paychecks(self.paychecks_path)), 3)
        self.assertIn("Added paycheck: Side gig on 11/17/26.", visible_text(self.follow(response)))

    def test_a_second_paycheck_on_the_same_day_adds_to_the_dashboard_income(self):
        self.post("/income/new", {**VALID, "check_date": "2026-11-10", "amount": "100.00"})

        _, html = self.get_page("/")

        self.assertIn("$1,300.00", visible_text(html))

    def test_mistakes_show_beside_their_fields_and_save_nothing(self):
        before = self.paychecks_path.read_text()

        response, html = self.post("/income/new", {"source": "", "check_date": "", "amount": "0"})

        self.assertEqual(response.status_code, 400)
        self.assertIn("Please fix 3 problems", visible_text(html))
        for name in ("source", "check_date", "amount"):
            note = re.search(rf'id="note-{name}"[^>]*>(.*?)</p>', html, re.S).group(1)
            with self.subTest(name=name):
                self.assertIn("Problem:", note)
        self.assertEqual(self.paychecks_path.read_text(), before)

    def test_what_was_typed_is_still_in_the_form(self):
        _, html = self.post("/income/new", {**VALID, "amount": "abc"})

        self.assertIn('value="Side gig"', html)
        self.assertIn('value="abc"', html)

    def test_it_needs_the_token(self):
        self.assertEqual(self.client.post("/income/new", data=VALID).status_code, 403)


class TestEditPaycheck(WebTestCase):
    def test_the_form_opens_filled_in(self):
        _, html = self.get_page(f"/income/{FIRST}")

        self.assertIn('value="Acme"', html)
        self.assertIn('value="2026-11-10"', html)
        self.assertIn('value="1200.00"', html)

    def test_saving_changes_only_that_paycheck_and_keeps_its_id(self):
        self.post(f"/income/{FIRST}", {**VALID, "source": "Acme", "amount": "1300.00", "check_date": "2026-11-10"})

        by_id = {str(p.id): p for p in load_paychecks(self.paychecks_path)}
        self.assertEqual(str(by_id[FIRST].amount.amount), "1300.00")
        self.assertEqual(str(by_id[SECOND].amount.amount), "1250.00")

    def test_a_bad_form_changes_nothing(self):
        before = self.paychecks_path.read_text()

        response, html = self.post(f"/income/{FIRST}", {**VALID, "amount": "-1"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.paychecks_path.read_text(), before)

    def test_an_unknown_paycheck_is_a_404(self):
        self.assertEqual(self.get_page("/income/99999999-9999-4999-8999-999999999999")[0].status_code, 404)


class TestDeletePaycheck(WebTestCase):
    def test_it_asks_first(self):
        _, html = self.get_page(f"/income/{FIRST}/delete")

        self.assertIn("Delete this paycheck?", html)
        self.assertEqual(len(load_paychecks(self.paychecks_path)), 2)

    def test_confirming_deletes_only_that_paycheck(self):
        response, _ = self.post(f"/income/{FIRST}/delete")

        self.assertEqual([str(p.id) for p in load_paychecks(self.paychecks_path)], [SECOND])
        self.assertIn("Deleted paycheck: Acme on 11/10/26.", visible_text(self.follow(response)))

    def test_it_needs_the_token_and_cannot_be_done_with_a_link(self):
        self.assertEqual(self.client.post(f"/income/{FIRST}/delete").status_code, 403)
        self.get_page(f"/income/{FIRST}/delete")

        self.assertEqual(len(load_paychecks(self.paychecks_path)), 2)


if __name__ == "__main__":
    unittest.main()
