from tests.web.helpers import WebTestCase, all_tables, table_rows, visible_text

LOAN_LINE = "44444444-4444"


def rows_of(html):
    """The forecast's main rows: (period, income, expenses, net), detail rows left out."""
    return [r["cells"] for r in table_rows(html, "forecast-table")
            if "detail-line" not in r["class"] and len(r["cells"]) == 4]


def groups_of(html):
    """The lines behind each pivot row, in order: a list of lists of cell texts."""
    groups = []
    for row in table_rows(html, "forecast-table"):
        if "pivot-row" in row["class"]:
            groups.append([])
        elif "detail-line" in row["class"]:
            groups[-1].append(row["cells"])
    return groups


class ForecastPageTests(WebTestCase):
    def test_the_page_is_called_cash_flow_in_the_menu_and_heading(self):
        _, html = self.get_page("/forecast")

        self.assertIn("<h1>Cash flow</h1>", html)
        self.assertIn("Cash flow · Budget", html)
        self.assertNotIn("Forecast", visible_text(html))

    def test_it_opens_on_twelve_months_by_pay_check(self):
        _, html = self.get_page("/forecast")
        text = visible_text(html)

        self.assertIn("By Pay Check: 11/13/26 to 11/12/27", text)
        self.assertIn('id="months" name="months" type="text" inputmode="numeric" size="3" value="12"', html)
        self.assertEqual("11/10/26 to 11/23/26", rows_of(html)[2][0].lstrip("▸ "))

    def test_by_pay_check_uses_whole_pay_windows_with_the_overdue_row_and_total(self):
        _, html = self.get_page("/forecast?by=check&months=2")
        rows = rows_of(html)

        self.assertEqual(["▸ Overdue (unpaid)", "", "−$66.99", ""], rows[1])
        self.assertEqual(["▸ 11/10/26 to 11/23/26", "$1,200.00", "−$79.99", "$1,120.01"], rows[2])
        self.assertEqual(["▸ 11/24/26 to 12/23/26", "$1,250.00", "−$181.98", "$1,068.02"], rows[3])
        self.assertEqual(["Total", "$2,450.00", "−$328.96", "$2,121.04"], rows[-1])

    def test_by_month_shows_whole_calendar_months_starting_with_this_one(self):
        _, html = self.get_page("/forecast?by=month&months=3")
        rows = rows_of(html)

        self.assertEqual(
            ["▸ November 2026", "▸ December 2026", "▸ January 2027", "Total"], [r[0] for r in rows[1:]]
        )
        self.assertIn("By Month: November 2026 to January 2027", visible_text(html))

    def test_by_month_counts_this_months_overdue_bill_once_inside_the_month(self):
        _, html = self.get_page("/forecast?by=month&months=1")

        self.assertNotIn("Overdue (unpaid)", visible_text(html))
        self.assertEqual(1, [line[0] for line in groups_of(html)[0]].count("11/07/26 NJCLASS Student Loan OVERDUE"))

    def test_money_out_is_shown_in_the_expense_style_and_a_loss_as_negative(self):
        _, html = self.get_page("/forecast?by=month&months=3")

        self.assertIn('<span class="outflow">−$181.98</span>', html)
        self.assertIn('<span class="negative">-$181.98</span>', html)

    def test_each_row_carries_what_is_behind_it_for_opening(self):
        _, html = self.get_page("/forecast?by=check&months=2")
        groups = groups_of(html)

        self.assertEqual(len(groups), 3)
        self.assertEqual(html.count('class="overdue pivot-row"'), 1)
        self.assertEqual(["11/07/26 NJCLASS Student Loan OVERDUE", "", "−$66.99", ""], groups[0][0])
        self.assertTrue(all("hidden" in part.split(">")[0] for part in html.split('<tr class="detail-line')[1:]))

    def test_a_window_lists_its_paychecks_under_income_and_bills_under_expenses(self):
        _, html = self.get_page("/forecast?by=check&months=2")
        lines = groups_of(html)[1]

        self.assertIn(["11/10/26 Acme", "$1,200.00", "", ""], lines)
        self.assertIn(["11/15/26 Dentist", "", "−$50.00", ""], lines)
        self.assertIn(["11/20/26 Gym Membership", "", "−$29.99", ""], lines)

    def test_detail_lines_show_neither_the_category_nor_the_word_paycheck(self):
        _, html = self.get_page("/forecast?by=check&months=2")
        text = " ".join(" ".join(line) for group in groups_of(html) for line in group)

        self.assertNotIn("(paycheck)", text)
        for category in ("Health", "Fitness", "Loan", "Utility"):
            self.assertNotIn(category, text.replace("Student Loan", ""))

    def test_a_row_lists_only_its_own_paychecks(self):
        _, html = self.get_page("/forecast?by=check&months=2")
        groups = groups_of(html)

        first_window = " ".join(" ".join(l) for l in groups[1])
        second_window = " ".join(" ".join(l) for l in groups[2])
        self.assertIn("$1,200.00", first_window)
        self.assertNotIn("$1,200.00", second_window)
        self.assertIn("$1,250.00", second_window)

    def test_the_overdue_row_lists_only_bills_no_other_row_covers(self):
        with open(self.expenses_path, "a", encoding="utf-8") as file:
            file.write("55555555-5555-4555-8555-555555555555,2026-10-11,,monthly,home,Landlord,,10.00,,2026-10-11,,\n")
        _, html = self.get_page("/forecast?by=check&months=2")
        groups = groups_of(html)

        overdue_list = " ".join(" ".join(l) for l in groups[0])
        first_window = " ".join(" ".join(l) for l in groups[1])
        self.assertIn("NJCLASS", overdue_list)
        self.assertNotIn("Landlord", overdue_list)
        self.assertIn("Landlord OVERDUE", first_window)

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
        self.assertIn("By Pay Check", visible_text(html))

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


class ForecastChartTests(WebTestCase):
    def test_the_chart_is_one_column_for_each_month_of_the_year_with_no_legend(self):
        _, html = self.get_page("/forecast")

        self.assertIn('id="forecast-chart"', html)
        self.assertIn('class="chart chart-columns chart-flow"', html)
        self.assertEqual(html.count('class="chart-hit"'), 12)
        self.assertNotIn("chart-key", html)
        self.assertNotIn("net-dot", html)

    def test_past_months_are_pale_and_the_line_turns_dashed_after_this_month(self):
        _, html = self.get_page("/forecast")             # today is 11/13/26

        self.assertIn(" pale", html)
        self.assertIn('class="net-line projected"', html)
        self.assertIn('data-tip="November 2026|Income $', html)

    def test_you_can_switch_the_year(self):
        _, html = self.get_page("/forecast?year=2027")

        self.assertIn('aria-label="Income, expenses and net for each month of 2027"', html)
        self.assertIn('data-tip="January 2027|', html)
        self.assertIn('aria-current="page">2027<', html)

    def test_a_year_that_is_not_offered_falls_back_to_this_year(self):
        _, html = self.get_page("/forecast?year=1999")

        self.assertIn("each month of 2026", html)
