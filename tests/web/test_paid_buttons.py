import re
import unittest

from tests.web.helpers import (
    DENTIST,
    LOAN,
    PHONE,
    WebTestCase,
    forms,
    table_rows,
    visible_text,
)


def paid_forms(html):
    return [f for f in forms(html) if f["action"].endswith("/paid")]


class TestPaidFromDashboard(WebTestCase):
    def test_each_upcoming_bill_has_a_paid_button_that_returns_to_the_dashboard(self):
        _, html = self.get_page("/")

        found = paid_forms(html)
        self.assertGreaterEqual(len(found), 1)
        self.assertTrue(all(f["hidden"]["next"] == "/" for f in found))

    def test_paying_moves_the_bill_forward_and_returns_with_a_notice(self):
        before = self.saved(LOAN).paid_through

        response, _ = self.post(f"/expenses/{LOAN}/paid", {"next": "/"})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/")
        self.assertNotEqual(self.saved(LOAN).paid_through, before)
        self.assertIn("Confirmed NJCLASS", visible_text(self.follow(response)))

    def test_the_notice_has_an_undo_button_that_takes_the_payment_back(self):
        before = self.saved(LOAN).paid_through
        response, _ = self.post(f"/expenses/{LOAN}/paid", {"next": "/"})
        html = self.follow(response)

        undo = [f for f in forms(html) if f["action"].endswith("/undo")]
        self.assertEqual(len(undo), 1)
        self.client.post(undo[0]["action"], data={**undo[0]["hidden"]})

        self.assertEqual(self.saved(LOAN).paid_through, before)

    def test_a_notice_is_shown_once(self):
        response, _ = self.post(f"/expenses/{LOAN}/paid", {"next": "/"})
        self.follow(response)

        _, html = self.get_page("/")

        self.assertNotIn("Confirmed NJCLASS", visible_text(html))


class TestPaidFromExpensesPage(WebTestCase):
    def test_it_returns_to_the_same_view_with_its_query(self):
        response, _ = self.post(
            f"/expenses/{LOAN}/paid", {"next": "/expenses?group=category"}
        )

        self.assertEqual(response.headers["Location"], "/expenses?group=category")

    def test_without_next_it_returns_to_the_dashboard(self):
        response, _ = self.post(f"/expenses/{LOAN}/paid")

        self.assertEqual(response.headers["Location"], "/")

    def test_another_site_in_next_is_ignored(self):
        response, _ = self.post(f"/expenses/{LOAN}/paid", {"next": "https://evil.example/"})

        self.assertEqual(response.headers["Location"], "/")

    def test_paying_an_unknown_expense_is_a_404(self):
        response, _ = self.post("/expenses/99999999-9999-4999-8999-999999999999/paid")

        self.assertEqual(response.status_code, 404)


class TestUndoAndErrors(WebTestCase):
    def test_undo_with_nothing_confirmed_says_so_and_changes_nothing(self):
        before = self.expenses_path.read_text()

        response, _ = self.post(f"/expenses/{DENTIST}/undo", {"next": "/"})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.expenses_path.read_text(), before)
        self.assertTrue(visible_text(self.follow(response)).strip())

    def test_paying_an_ended_expense_gives_an_error_notice(self):
        self.post(f"/expenses/{DENTIST}", {
            "merchant": "Dentist", "amount": "50.00", "category": "health",
            "frequency": "monthly", "start_date": "2026-01-15", "end_date": "2026-02-15",
            "description": "", "card_id": "", "paid_through": "2026-02-15",
        })

        response, _ = self.post(f"/expenses/{DENTIST}/paid", {"next": "/"})

        self.assertEqual(response.status_code, 302)
        self.assertIn("flash-error", self.follow(response))

    def test_notice_text_is_escaped(self):
        self.post(f"/expenses/{DENTIST}", {
            "merchant": "<script>x</script>", "amount": "50.00", "category": "health",
            "frequency": "monthly", "start_date": "2026-01-15", "end_date": "",
            "description": "", "card_id": "", "paid_through": "2026-10-15",
        })
        response, _ = self.post(f"/expenses/{DENTIST}/paid", {"next": "/"})

        html = self.follow(response)

        self.assertNotIn("<script>x</script>", html)


class TestTracking(WebTestCase):
    def test_start_tracking_all_tracks_every_untracked_bill(self):
        response, _ = self.post("/expenses/start-tracking", {"next": "/"})

        self.assertEqual(response.status_code, 302)
        for expense_id in (DENTIST, PHONE):
            with self.subTest(expense_id=expense_id):
                self.assertIsNotNone(self.saved(expense_id).paid_through)

    def test_it_does_not_change_bills_already_tracked(self):
        before = self.saved(LOAN).paid_through

        self.post("/expenses/start-tracking", {"next": "/"})

        self.assertEqual(self.saved(LOAN).paid_through, before)

    def test_track_one_bill_leaves_the_others_untracked(self):
        self.post(f"/expenses/{DENTIST}/track", {"next": "/expenses"})

        self.assertIsNotNone(self.saved(DENTIST).paid_through)
        self.assertIsNone(self.saved(PHONE).paid_through)

    def test_the_dashboard_hint_says_which_bills_and_offers_two_actions(self):
        _, html = self.get_page("/")
        text = visible_text(html)

        self.assertIn("not tracked", text)
        self.assertIn('data-action="start-tracking"', html)
        self.assertIn("filter=untracked", html)

    def test_the_hint_disappears_once_everything_is_tracked(self):
        self.post("/expenses/start-tracking", {"next": "/"})

        _, html = self.get_page("/")

        self.assertNotIn('data-action="start-tracking"', html)

    def test_dashboard_merchants_link_to_their_edit_pages(self):
        _, html = self.get_page("/")

        self.assertIn(f'href="/expenses/{DENTIST}"', html)


if __name__ == "__main__":
    unittest.main()
