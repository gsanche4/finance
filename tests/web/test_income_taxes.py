from budget_planner.storage.paycheck_csv import load_paychecks
from budget_planner.web.income import check_form

from tests.web.helpers import WebTestCase, table_rows, visible_text
from tests.web.test_income_pages import FIRST, VALID


class TestTaxesInTheForm(WebTestCase):
    def test_taxes_are_optional(self):
        paycheck, errors, _ = check_form(VALID)

        self.assertEqual(errors, {})
        self.assertEqual(str(paycheck.federal_tax.amount), "0.00")

    def test_taxes_are_kept_when_given(self):
        paycheck, _, _ = check_form({**VALID, "federal_tax": "70.25", "state_tax": "20"})

        self.assertEqual(str(paycheck.federal_tax.amount), "70.25")
        self.assertEqual(str(paycheck.state_tax.amount), "20.00")

    def test_a_negative_or_bad_tax_is_named(self):
        for bad in ("-5", "abc"):
            with self.subTest(bad=bad):
                paycheck, errors, _ = check_form({**VALID, "federal_tax": bad})

                self.assertIsNone(paycheck)
                self.assertEqual(list(errors), ["federal_tax"])


class TestTaxCellsAndSummary(WebTestCase):
    def set_tax(self, field, value):
        return self.post(f"/income/{FIRST}/cell", {"field": field, "value": value})

    def test_a_tax_can_be_edited_in_the_table_and_is_saved(self):
        response, _ = self.set_tax("federal_tax", "70.00")

        self.assertEqual(response.status_code, 200)
        saved = next(p for p in load_paychecks(self.paychecks_path) if str(p.id) == FIRST)
        self.assertEqual(str(saved.federal_tax.amount), "70.00")

    def test_a_bad_tax_cell_is_refused(self):
        response, text = self.set_tax("state_tax", "-1")

        self.assertEqual(response.status_code, 400)
        self.assertIn("negative", text)

    def test_a_row_can_be_added_with_taxes(self):
        response, _ = self.post("/income/add", {**VALID, "federal_tax": "10.00", "state_tax": "5.00"})

        self.assertEqual(response.status_code, 200)
        added = next(p for p in load_paychecks(self.paychecks_path) if p.source == "Side gig")
        self.assertEqual(str(added.state_tax.amount), "5.00")

    def test_the_summary_adds_up_the_year_with_taxes_subtracted_in_red(self):
        self.set_tax("federal_tax", "100.00")
        self.set_tax("state_tax", "30.00")

        _, html = self.get_page("/income?view=paychecks")
        text = visible_text(html)

        self.assertIn("Income Summary", text)
        self.assertIn("Acme $2,580.00 −$100.00 −$30.00 — $2,450.00", text)    # 1200 + 1250 + 130 tax
        self.assertIn("Total $2,580.00 −$100.00 −$30.00 — $2,450.00", text)

    def test_the_table_shows_gross_taxes_and_take_home_for_each_row(self):
        self.set_tax("federal_tax", "100.00")
        self.post(f"/income/{FIRST}/cell", {"field": "gross", "value": "1350.00"})

        _, html = self.get_page("/income?view=paychecks")
        rows = table_rows(html, "income-table")

        self.assertEqual(rows[2]["cells"][1:8],
                         ["11/10/26", "Acme", "$1,350.00", "$100.00", "—", "$50.00", "$1,200.00"])

    def test_a_year_with_no_paychecks_falls_back_to_this_year(self):
        _, html = self.get_page("/income?view=paychecks&year=1999")

        self.assertIn("Total $2,450.00 — — — $2,450.00", visible_text(html))

    def test_expected_checks_from_shifts_are_not_in_the_summary(self):
        from datetime import date
        from tests.web.test_schedule_pages import _job, _shift
        from budget_planner.storage.job_csv import add_job
        from budget_planner.storage.shift_csv import add_shift
        job = _job()
        add_job(self.directory / "jobs.csv", job)
        add_shift(self.directory / "shifts.csv", _shift(job, date(2026, 11, 9)))

        _, html = self.get_page("/income?view=paychecks")
        text = visible_text(html)

        self.assertIn("Expected From Shifts", text)
        self.assertIn("Total $2,450.00 — — — $2,450.00", text)


class TestGross(WebTestCase):
    def cell(self, field, value):
        return self.post(f"/income/{FIRST}/cell", {"field": field, "value": value})

    def test_gross_can_be_entered_and_is_kept_apart_from_take_home(self):
        response, _ = self.cell("gross", "1500.00")

        self.assertEqual(response.status_code, 200)
        saved = next(p for p in load_paychecks(self.paychecks_path) if str(p.id) == FIRST)
        self.assertEqual((str(saved.gross.amount), str(saved.amount.amount)), ("1500.00", "1200.00"))

    def test_gross_below_take_home_plus_taxes_is_refused_on_the_gross_field(self):
        self.cell("federal_tax", "100.00")

        response, text = self.cell("gross", "1250.00")      # 1200 + 100 > 1250

        self.assertEqual(response.status_code, 400)
        self.assertIn("gross pay must be at least", text)

    def test_gross_can_be_cleared_again(self):
        self.cell("gross", "1500.00")

        response, _ = self.cell("gross", "")

        self.assertEqual(response.status_code, 200)
        saved = next(p for p in load_paychecks(self.paychecks_path) if str(p.id) == FIRST)
        self.assertIsNone(saved.gross)

    def test_a_row_can_be_added_with_gross(self):
        response, _ = self.post("/income/add", {**VALID, "gross": "400.00"})

        self.assertEqual(response.status_code, 200)
        added = next(p for p in load_paychecks(self.paychecks_path) if p.source == "Side gig")
        self.assertEqual(str(added.gross.amount), "400.00")

    def test_the_summary_uses_entered_gross_not_take_home_plus_taxes(self):
        self.cell("gross", "1500.00")

        _, html = self.get_page("/income?view=paychecks")

        self.assertIn("Total $2,750.00 — — −$300.00 $2,450.00", visible_text(html))      # 1500 + 1250 (no gross: take home)

    def test_other_is_worked_out_in_the_row_and_the_summary(self):
        self.cell("federal_tax", "100.00")
        self.cell("gross", "1500.00")          # 1500 - 1200 - 100 = 200 other

        _, html = self.get_page("/income?view=paychecks")

        self.assertEqual(table_rows(html, "income-table")[2]["cells"][1:8],
                         ["11/10/26", "Acme", "$1,500.00", "$100.00", "—", "$200.00", "$1,200.00"])
        self.assertIn("Total $2,750.00 −$100.00 — −$200.00 $2,450.00", visible_text(html))


class TestSummaryBySource(WebTestCase):
    def test_each_source_is_one_row_with_a_total_row_under_them(self):
        self.post("/income/add", {**VALID, "source": "side GIG", "check_date": "2026-11-17", "amount": "100.00"})
        self.post("/income/add", {**VALID, "source": "Side Gig", "check_date": "2026-11-18", "amount": "50.00"})

        _, html = self.get_page("/income?view=paychecks")
        text = visible_text(html)

        self.assertIn("Acme $2,450.00 — — — $2,450.00", text)
        self.assertEqual(text.count("Side Gig $150.00"), 1)       # two spellings, one source
        self.assertIn("Total $2,600.00 — — — $2,600.00", text)
        self.assertLess(text.index("Acme $2,450.00"), text.index("Side Gig $150.00"))   # biggest first

    def test_sources_already_used_are_offered_when_typing_one(self):
        _, html = self.get_page("/income?view=paychecks")

        self.assertIn('<datalist id="source-list"><option value="Acme"></datalist>', html)
        _, js = self.get_page("/static/income.js")
        self.assertIn('"list", "source-list"', js)

    def test_the_page_refreshes_the_summary_after_a_cell_is_saved(self):
        _, js = self.get_page("/static/income.js")

        self.assertIn("refreshSummary()", js)
        self.assertIn('"income-summary"', js)


class TestIncomeCharts(WebTestCase):
    def test_the_summary_has_a_take_home_by_month_chart_with_a_table_for_readers(self):
        _, html = self.get_page("/income?view=paychecks")

        self.assertIn('aria-label="Take-home income by month, 2026"', html)
        self.assertIn('data-tip="Nov 2026|Take home $2,450.00', html)

    def test_an_empty_year_has_no_chart(self):
        self.paychecks_path.write_text("id,source,check_date,amount\n", encoding="utf-8")

        _, html = self.get_page("/income?view=paychecks")

        self.assertNotIn("chart-columns", html)
