import re
import unittest
from datetime import date

from tests.web.helpers import (
    EXPENSES,
    EXPENSES_HEADER,
    PAYCHECKS,
    TODAY,
    WebTestCase,
    all_tables,
    table_rows,
    visible_text,
)


class TestDashboardPage(WebTestCase):
    def setUp(self):
        super().setUp()
        self.response, self.html = self.get_page("/")

    def test_it_loads_as_an_html_page(self):
        self.assertEqual(self.response.status_code, 200)
        self.assertIn("text/html", self.response.content_type)

    def test_it_is_a_proper_document(self):
        self.assertIn('<html lang="en">', self.html)
        self.assertIn("<main", self.html)
        self.assertIn('name="viewport"', self.html)

    def test_it_names_today(self):
        self.assertIn("Friday, November 13, 2026", self.html)

    def test_the_upcoming_table_lists_each_bill_soonest_first(self):
        rows = table_rows(self.html, "upcoming")
        merchants = [r["cells"][0] for r in rows[1:5]]

        self.assertEqual(
            merchants,
            ["NJCLASS Student loan", "Dentist not tracked", "Gym Membership not tracked", "Phone Co Phone bill not tracked"],
        )

    def test_each_row_shows_category_amount_and_due_date(self):
        rows = table_rows(self.html, "upcoming")

        self.assertEqual(rows[2]["cells"][1:4], ["Health", "$50.00", "11/15/26"])

    def test_the_overdue_bill_is_marked_in_text_and_in_its_row_class(self):
        rows = table_rows(self.html, "upcoming")
        loan = rows[1]

        self.assertIn("overdue", loan["class"])
        self.assertIn("6 days overdue", loan["cells"][3])

    def test_bills_in_the_current_pay_window_have_their_own_class(self):
        rows = table_rows(self.html, "upcoming")

        self.assertIn("in-window", rows[2]["class"])      # Dentist
        self.assertIn("in-window", rows[3]["class"])      # Gym
        self.assertNotIn("in-window", rows[4]["class"])   # Phone

    def test_the_total_sits_in_the_amount_column(self):
        rows = table_rows(self.html, "upcoming")

        header_cells = rows[0]["cells"]
        self.assertEqual(rows[-1]["cells"].index("$181.98"), header_cells.index("Amount"))

    def test_the_category_column_can_be_hidden_on_small_screens_without_breaking_rows(self):
        self.assertEqual(self.html.count('class="hide-narrow"'), 6)   # header + 4 rows + total

    def test_the_footer_totals_the_upcoming_bills(self):
        rows = table_rows(self.html, "upcoming")

        self.assertEqual(rows[-1]["cells"][:3], ["Total", "", "$181.98"])

    def test_the_heading_counts_overdue_bills(self):
        self.assertIn("1 overdue", self.html)

    def test_it_says_how_many_bills_are_not_tracked(self):
        self.assertIn("3 bill(s) aren't tracked yet", visible_text(self.html))

    def test_the_pay_window_shows_income_expenses_and_take_home(self):
        self.assertIn("11/10/26 to 11/23/26 (14 days)", visible_text(self.html))
        for text in ("$1,200.00", "$146.98", "$1,053.02"):
            with self.subTest(text=text):
                self.assertIn(text, self.html)

    def test_the_pay_window_says_how_much_overdue_was_carried_in(self):
        self.assertIn("Expenses include $66.99 overdue from before this window.", self.html)

    def test_the_category_summary_shows_totals_and_shares_for_the_month(self):
        text = " ".join(" ".join(r["cells"]) for t in all_tables(self.html).values() for r in t)

        self.assertIn("November 2026", self.html)
        self.assertIn("Loan $66.99 36.8%", text)
        self.assertIn("Health $50.00 27.5%", text)

    def test_a_list_of_expenses_is_plain_positive_because_nothing_is_subtracted(self):
        html = self.html

        self.assertNotIn("outflow", html.split('id="pay-window"')[0])        # the upcoming table
        self.assertNotIn("outflow", html.split('id="categories"')[1])        # the category summary
        self.assertNotIn("−$", html.split('id="categories"')[1])

    def test_the_pay_windows_expenses_are_negative_because_they_come_out_of_income(self):
        html = self.html

        self.assertIn('<span class="outflow">−$146.98</span>', html)

    def test_income_and_take_home_are_not_styled_as_money_out(self):
        text = visible_text(self.html)

        self.assertIn("Income $1,200.00", text)
        self.assertIn("Take home $1,053.02", text)

    def test_the_pay_window_links_to_the_cash_flow_page(self):
        self.assertIn('id="see-forecast" href="/forecast"', self.html)
        self.assertIn("View cash flow", visible_text(self.html))

    def test_every_table_header_says_what_it_heads(self):
        self.assertIn('scope="col"', self.html)

    def test_there_is_no_status_column_or_legend_because_the_due_cell_says_it_in_words(self):
        text = visible_text(self.html)

        self.assertNotIn("not confirmed as paid", text)
        self.assertNotIn("Status", text)
        self.assertIn("days overdue", text)


class TestWithoutData(WebTestCase):
    expenses = EXPENSES_HEADER
    paychecks = "id,source,check_date,amount\n"

    def test_empty_states_are_friendly(self):
        response, html = self.get_page("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("No expenses found.", html)
        self.assertIn("No expenses in this period.", html)
        self.assertIn("No paychecks entered yet", html)

    def test_no_overdue_badge_or_tracking_hint_appears(self):
        _, html = self.get_page("/")

        self.assertNotIn("overdue</span>", html)
        self.assertNotIn("tracked yet", html)


class TestMissingPaychecksFile(WebTestCase):
    def test_a_missing_paychecks_file_just_means_none_entered(self):
        self.paychecks_path.unlink()

        response, html = self.get_page("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("No paychecks entered yet", html)


class TestTheDateComesFromTheApp(WebTestCase):
    def test_a_different_today_gives_a_different_page(self):
        self.today = date(2026, 12, 31)

        _, html = self.get_page("/")

        self.assertIn("Thursday, December 31, 2026", html)
        self.assertIn("December 2026", html)


class TestBrokenData(WebTestCase):
    def test_a_broken_expenses_file_shows_a_clear_error_page(self):
        self.expenses_path.write_text(EXPENSES_HEADER + ",,,,,,,,,\n", encoding="utf-8")

        response, html = self.get_page("/")

        self.assertEqual(response.status_code, 500)
        self.assertIn("Could Not Load Your Data", html)
        self.assertIn("line 2", html)

    def test_the_error_page_does_not_leak_a_stack_trace(self):
        self.expenses_path.write_text(EXPENSES_HEADER + ",,,,,,,,,\n", encoding="utf-8")

        _, html = self.get_page("/")

        self.assertNotIn("Traceback", html)

    def test_a_missing_expenses_file_shows_the_error_page(self):
        self.expenses_path.unlink()

        response, html = self.get_page("/")

        self.assertEqual(response.status_code, 500)
        self.assertIn("Could Not Load Your Data", html)

    def test_a_broken_paychecks_file_shows_the_error_page(self):
        self.paychecks_path.write_text("id,source\n", encoding="utf-8")

        response, html = self.get_page("/")

        self.assertEqual(response.status_code, 500)
        self.assertIn("missing column", html)


class TestSecurity(WebTestCase):
    def test_a_foreign_host_name_is_refused(self):
        response, _ = self.get_page("/", headers={"Host": "evil.example"})

        self.assertEqual(response.status_code, 400)

    def test_a_foreign_host_with_a_port_is_refused(self):
        response, _ = self.get_page("/", headers={"Host": "evil.example:8765"})

        self.assertEqual(response.status_code, 400)

    def test_a_look_alike_host_is_refused(self):
        response, _ = self.get_page("/", headers={"Host": "localhost.evil.example"})

        self.assertEqual(response.status_code, 400)

    def test_this_computers_own_names_are_accepted(self):
        for host in ["127.0.0.1", "127.0.0.1:8765", "localhost", "localhost:8765", "[::1]:8765"]:
            with self.subTest(host=host):
                response, _ = self.get_page("/", headers={"Host": host})
                self.assertEqual(response.status_code, 200)

    def test_pages_are_sent_with_protective_headers(self):
        response, _ = self.get_page("/")

        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")

    def test_error_pages_have_the_headers_too(self):
        response, _ = self.get_page("/nowhere")

        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

    def test_text_from_your_data_cannot_inject_html(self):
        evil = '<script>alert("x")</script>'
        self.expenses_path.write_text(
            EXPENSES_HEADER
            + f'55555555-5555-4555-8555-555555555555,2026-01-15,,monthly,"<b>cat</b>",'
              f'"{evil.replace(chr(34), chr(34) * 2)}",,5.00,,\n',
            encoding="utf-8",
        )

        _, html = self.get_page("/")

        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<b>cat</b>", html)

    def test_the_page_loads_nothing_from_other_sites(self):
        _, html = self.get_page("/")

        self.assertNotIn("http://", html.replace("http://www.w3.org", ""))
        self.assertNotIn("https://", html)
        scripts = re.findall(r"<script[^>]*>.*?</script>", html, flags=re.S)
        for script in scripts:              # only our own files, never code written into the page
            self.assertRegex(script, r'^<script src="/static/[\w.-]+" defer></script>$')
        self.assertEqual(html.count("<script"), len(scripts))

    def test_the_page_cannot_be_changed_by_posting_to_it(self):
        response = self.client.post("/")

        self.assertIn(response.status_code, (403, 405))


class TestOtherPages(WebTestCase):
    def test_an_unknown_address_gives_a_friendly_404(self):
        response, html = self.get_page("/nowhere")

        self.assertEqual(response.status_code, 404)
        self.assertIn("Page Not Found", html)
        self.assertIn("Back to the dashboard", html)

    def test_the_stylesheet_is_served(self):
        response = self.client.get("/static/style.css")

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/css", response.content_type)

    def test_the_page_links_to_the_stylesheet(self):
        _, html = self.get_page("/")

        self.assertIn('href="/static/style.css"', html)

    def test_the_navigation_marks_the_current_page(self):
        _, html = self.get_page("/")

        self.assertIn('aria-current="page"', html)


if __name__ == "__main__":
    unittest.main()


class TestCategoryDonut(WebTestCase):
    def test_the_dashboard_draws_a_ring_and_each_category_row_has_its_colour_swatch(self):
        _, html = self.get_page("/")

        self.assertIn('class="donut-row"', html)
        self.assertEqual(html.count('class="arc s'), 4)           # four categories this month
        self.assertEqual(html.count('class="swatch b'), 4)
        self.assertIn("$181.98", visible_text(html))               # the total in the middle

    def test_a_category_keeps_the_same_colour_on_the_ring_and_in_the_table(self):
        _, html = self.get_page("/")

        ring = set(re.findall(r'class="arc s(\d)"', html))
        table = set(re.findall(r'class="swatch b(\d)"', html))
        self.assertEqual(ring, table)
