from tests.web.helpers import WebTestCase, all_tables, table_rows, visible_text

LOAN_LINE = "44444444-4444"


def rows_of(html):
    """The forecast's main rows: (period, income, expenses, net), detail rows left out."""
    return [r["cells"] for r in table_rows(html, "forecast-table")
            if r["class"] != "detail-row" and len(r["cells"]) == 4]


class ForecastPageTests(WebTestCase):
    def test_it_opens_on_twelve_months_by_pay_check(self):
        _, html = self.get_page("/forecast")
        text = visible_text(html)

        self.assertIn("By pay check: 11/13/26 to 11/12/27", text)
        self.assertIn('id="months" name="months" type="text" inputmode="numeric" size="3" value="12"', html)
        self.assertEqual("11/10/26 to 11/23/26", rows_of(html)[2][0].lstrip("▸ "))

    def test_by_pay_check_uses_whole_pay_windows_with_the_overdue_row_and_total(self):
        _, html = self.get_page("/forecast?by=check&months=2")
        rows = rows_of(html)

        self.assertEqual(["▸ Overdue (unpaid)", "", "−$66.99", ""], rows[1])
        self.assertEqual(["▸ 11/10/26 to 11/23/26", "$1,200.00", "−$79.99", "$1,120.01"], rows[2])
        self.assertEqual(["▸ 11/24/26 to 12/23/26", "$1,250.00", "−$181.98", "$1,068.02"], rows[3])
        self.assertEqual(["Total", "$2,450.00", "−$328.96", "$2,121.04"], rows[-1])

    def test_by_month_has_partial_months(self):
        _, html = self.get_page("/forecast?by=month")
        rows = rows_of(html)

        self.assertEqual("▸ 11/13/26 to 11/30/26", rows[2][0])
        self.assertEqual("▸ December 2026", rows[3][0])

    def test_money_out_is_shown_in_the_expense_style_and_a_loss_as_negative(self):
        _, html = self.get_page("/forecast?by=month&months=3")

        self.assertIn('<span class="outflow">−$181.98</span>', html)
        self.assertIn('<span class="negative">-$181.98</span>', html)

    def test_each_row_carries_what_is_behind_it_for_opening(self):
        _, html = self.get_page("/forecast?by=check&months=2")
        tables = all_tables(html)
        bills = [t for t in tables.values() if any("Dentist" in " ".join(r["cells"]) for r in t)]

        self.assertEqual(html.count('class="detail-row"'), 3)
        self.assertEqual(html.count('class="overdue pivot-row"'), 1)
        self.assertTrue(bills)
        first = tables["table1"]       # the overdue row's bills
        self.assertEqual(["11/07/26", "NJCLASS Student Loan", "Loan OVERDUE", "−$66.99"], first[0]["cells"])

    def test_a_window_lists_its_paychecks_and_bills(self):
        _, html = self.get_page("/forecast?by=check&months=2")
        text = visible_text(html)

        self.assertIn("Acme (paycheck) $1,200.00", text)
        self.assertIn("Dentist Health −$50.00", text)
        self.assertIn("Gym Membership Fitness −$29.99", text)

    def test_a_row_lists_only_its_own_paychecks(self):
        _, html = self.get_page("/forecast?by=check&months=2")
        tables = all_tables(html)

        first_window = " ".join(" ".join(r["cells"]) for r in tables["table2"])
        second_window = " ".join(" ".join(r["cells"]) for r in tables["table3"])
        self.assertIn("$1,200.00", first_window)
        self.assertNotIn("$1,200.00", second_window)
        self.assertIn("$1,250.00", second_window)

    def test_the_overdue_row_lists_only_bills_no_other_row_covers(self):
        with open(self.expenses_path, "a", encoding="utf-8") as file:
            file.write("55555555-5555-4555-8555-555555555555,2026-10-11,,monthly,home,Landlord,,10.00,,2026-10-11,,\n")
        _, html = self.get_page("/forecast?by=check&months=2")
        tables = all_tables(html)

        overdue_list = " ".join(" ".join(r["cells"]) for r in tables["table1"])
        first_window = " ".join(" ".join(r["cells"]) for r in tables["table2"])
        self.assertIn("NJCLASS", overdue_list)
        self.assertNotIn("Landlord", overdue_list)
        self.assertIn("Landlord Home OVERDUE", first_window)

    def test_the_script_that_opens_rows_is_an_external_file(self):
        _, html = self.get_page("/forecast")

        self.assertIn('src="/static/forecast.js"', html)
        self.assertNotIn("<script>", html)

    def test_months_outside_one_to_sixty_are_refused_with_a_message(self):
        for text in ("0", "61", "abc", "2.5"):
            with self.subTest(text=text):
                response, html = self.get_page(f"/forecast?months={text}")
                self.assertEqual(400, response.status_code)
                self.assertIn("from 1 to 60", visible_text(html))

    def test_a_longer_range_is_accepted(self):
        response, _ = self.get_page("/forecast?months=60")
        self.assertEqual(200, response.status_code)

    def test_unknown_grouping_falls_back_to_pay_check(self):
        _, html = self.get_page("/forecast?by=zzz")
        self.assertIn("By pay check", visible_text(html))

    def test_by_check_without_paychecks_explains(self):
        self.paychecks_path.write_text("id,source,check_date,amount\n", encoding="utf-8")
        lines = self.expenses_path.read_text(encoding="utf-8").splitlines(True)
        self.expenses_path.write_text("".join(l for l in lines if LOAN_LINE not in l), encoding="utf-8")
        _, html = self.get_page("/forecast?by=check")
        self.assertIn("No pay windows in this period", visible_text(html))


class NavigationTests(WebTestCase):
    def test_the_menu_has_forecast_and_categories_and_no_pay_windows_page(self):
        _, html = self.get_page("/expenses")

        self.assertIn('href="/forecast"', html)
        self.assertIn('href="/categories"', html)
        self.assertNotIn("/pay-windows", html)
        self.assertEqual(self.client.get("/pay-windows").status_code, 404)
