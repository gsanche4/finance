from tests.web.helpers import WebTestCase, table_rows, visible_text


class PayWindowsPageTests(WebTestCase):
    def test_opens_on_the_current_window_with_its_totals(self):
        response, html = self.get_page("/pay-windows")
        self.assertEqual(200, response.status_code)
        text = visible_text(html)
        self.assertIn("11/10/26 to 11/23/26 (this pay window)", text)
        self.assertIn("Income $1,200.00", text)
        self.assertIn("Expenses $146.98", text)
        self.assertIn("Left over $1,053.02", text)

    def test_lists_the_bills_and_marks_the_overdue_one_carried_in(self):
        _, html = self.get_page("/pay-windows")
        rows = table_rows(html, "window-bills")[1:]
        self.assertEqual(["11/07/26", "NJCLASS Student Loan", "Loan", "$66.99", "OVERDUE"], rows[0]["cells"])
        self.assertEqual("overdue", rows[0]["class"])
        self.assertEqual(["11/15/26", "11/20/26"], [r["cells"][0] for r in rows[1:]])
        self.assertIn("Includes $66.99 of unpaid bills from before this window", visible_text(html))

    def test_another_window_can_be_chosen_and_does_not_carry_overdue(self):
        _, html = self.get_page("/pay-windows?check=2026-11-24")
        text = visible_text(html)
        self.assertIn("11/24/26 to 12/23/26", text)
        self.assertNotIn("this pay window", text)
        self.assertNotIn("unpaid bills from before", text)
        self.assertIn("Income $1,250.00", text)

    def test_links_to_the_neighbouring_checks(self):
        _, html = self.get_page("/pay-windows?check=2026-11-24")
        self.assertIn('href="/pay-windows?check=2026-11-10"', html)
        self.assertNotIn('id="later"', html)

    def test_unknown_check_date_says_so_and_shows_the_current_window(self):
        response, html = self.get_page("/pay-windows?check=2026-01-01")
        self.assertIn("No paycheck has that check date.", visible_text(html))
        self.assertIn("this pay window", visible_text(html))

    def test_garbage_check_date_says_so(self):
        _, html = self.get_page("/pay-windows?check=nope")
        self.assertIn("That is not a date.", visible_text(html))

    def test_no_paychecks_shows_a_hint(self):
        self.paychecks_path.write_text("id,source,check_date,amount\n", encoding="utf-8")
        response, html = self.get_page("/pay-windows")
        self.assertEqual(200, response.status_code)
        self.assertIn("No paychecks yet", visible_text(html))


class ForecastPageTests(WebTestCase):
    def test_by_month_has_partial_months_overdue_row_and_total(self):
        _, html = self.get_page("/forecast")
        rows = [r["cells"] for r in table_rows(html, "forecast-table")]
        self.assertEqual(["Overdue (unpaid)", "", "$66.99", ""], rows[1])
        self.assertEqual(["11/13/26 to 11/30/26", "$1,250.00", "$79.99", "$1,170.01"], rows[2])
        self.assertEqual("December 2026", rows[3][0])
        self.assertEqual(["Total", "$1,250.00", "$612.93", "$637.07"], rows[-1])

    def test_by_check_uses_whole_pay_windows(self):
        _, html = self.get_page("/forecast?by=check&months=2")
        rows = [r["cells"] for r in table_rows(html, "forecast-table")]
        self.assertEqual("11/10/26 to 11/23/26", rows[2][0])
        self.assertEqual("11/24/26 to 12/23/26", rows[3][0])

    def test_months_outside_one_to_sixty_are_refused_with_a_message(self):
        for text in ("0", "61", "abc", "2.5"):
            with self.subTest(text=text):
                response, html = self.get_page(f"/forecast?months={text}")
                self.assertEqual(400, response.status_code)
                self.assertIn("from 1 to 60", visible_text(html))

    def test_a_longer_range_is_accepted(self):
        response, _ = self.get_page("/forecast?months=60")
        self.assertEqual(200, response.status_code)

    def test_unknown_grouping_falls_back_to_month(self):
        _, html = self.get_page("/forecast?by=zzz")
        self.assertIn("By month", visible_text(html))

    def test_by_check_without_paychecks_explains(self):
        self.paychecks_path.write_text("id,source,check_date,amount\n", encoding="utf-8")
        lines = self.expenses_path.read_text(encoding="utf-8").splitlines(True)
        self.expenses_path.write_text("".join(l for l in lines if "44444444-4444" not in l), encoding="utf-8")
        _, html = self.get_page("/forecast?by=check")
        self.assertIn("No pay windows in this period", visible_text(html))


class CategoriesPageTests(WebTestCase):
    def test_defaults_to_this_month_biggest_first_with_shares(self):
        _, html = self.get_page("/categories")
        rows = [r["cells"] for r in table_rows(html, "category-table")]
        self.assertEqual(["Loan", "$66.99", "36.8%"], rows[1])
        self.assertEqual(["Fitness", "$29.99", "16.5%"], rows[4])
        self.assertEqual("$181.98", rows[5][1])
        self.assertIn("November 2026", visible_text(html))

    def test_another_month_can_be_chosen(self):
        _, html = self.get_page("/categories?month=2027-02")
        self.assertIn("February 2027", visible_text(html))
        self.assertIn('href="/categories?month=2027-01"', html)
        self.assertIn('href="/categories?month=2027-03"', html)

    def test_a_month_before_everything_started_is_empty(self):
        _, html = self.get_page("/categories?month=2020-01")
        self.assertIn("No expenses in this month.", visible_text(html))

    def test_bad_month_is_refused_and_shows_this_month(self):
        for text in ("x", "2026-13", "2026-1", "26-11"):
            with self.subTest(text=text):
                response, html = self.get_page(f"/categories?month={text}")
                self.assertEqual(400, response.status_code)
                self.assertIn("Enter a month like 2026-11.", visible_text(html))


class NavigationTests(WebTestCase):
    def test_every_page_links_to_the_reports(self):
        _, html = self.get_page("/expenses")
        for path in ("/pay-windows", "/forecast", "/categories"):
            self.assertIn(f'href="{path}"', html)
