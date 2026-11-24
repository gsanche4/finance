from tests.web.helpers import DENTIST, GYM, LOAN, WebTestCase, visible_text

# WebTestCase: today is 11/13; the current pay window is 11/10 up to 11/24.
#   Loan: tracked, paid through 10/07, so its 11/07 bill is overdue and from before the window (66.99)
#   Dentist 11/15 (50.00) and Gym 11/20 (29.99): not tracked, due later in the window
#   Phone: next due 12/07, after the window


def card_text(html: str) -> str:
    start = html.index('id="still-to-pay"')
    end = html.index("</section>", start)
    return visible_text(html[start:end])


class TestStillToPayCard(WebTestCase):
    def test_the_card_adds_up_overdue_and_upcoming_bills(self):
        _, html = self.get_page("/")
        text = card_text(html)

        self.assertIn("Still To Pay", text)
        self.assertIn("3 bills due by", text)
        self.assertIn("Includes $66.99 overdue.", text)
        self.assertIn("$146.98", text)
        self.assertNotIn("Coming up", text)

    def test_it_says_which_day_the_window_runs_to(self):
        _, html = self.get_page("/")
        self.assertIn("due by 11/23/26", card_text(html))

    def test_a_bill_confirmed_paid_leaves_the_total(self):
        self.post(f"/expenses/{GYM}/paid")
        _, html = self.get_page("/")
        text = card_text(html)

        self.assertIn("2 bills", text)
        self.assertIn("$116.99", text)

    def test_paying_the_overdue_bill_drops_the_overdue_line(self):
        self.post(f"/expenses/{LOAN}/paid")
        _, html = self.get_page("/")
        text = card_text(html)

        self.assertNotIn("overdue", text)
        self.assertIn("$79.99", text)

    def test_it_explains_that_untracked_bills_count_from_today(self):
        _, html = self.get_page("/")
        self.assertIn("Bills that are not tracked yet count only from today.", card_text(html))

    def test_with_nothing_left_it_says_so(self):
        for expense in (GYM, DENTIST, LOAN):
            self.post(f"/expenses/{expense}/paid")
        _, html = self.get_page("/")
        self.assertIn("Nothing left to pay in this pay window.", card_text(html))

    def test_without_a_current_pay_window_there_is_no_card(self):
        self.paychecks_path.write_text("id,source,check_date,amount\n", encoding="utf-8")
        _, html = self.get_page("/")
        self.assertNotIn('id="still-to-pay"', html)

    def test_the_amounts_are_plain_not_red_with_a_minus(self):
        _, html = self.get_page("/")
        start = html.index('id="still-to-pay"')
        card = html[start:html.index("</section>", start)]
        self.assertNotIn("outflow", card)
        self.assertNotIn("−$", card)
