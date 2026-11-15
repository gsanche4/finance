import unittest

from budget_planner.web.security import safe_next

from tests.web.helpers import DENTIST, LOAN, WebTestCase, forms


class TestChangesNeedTheToken(WebTestCase):
    def paid(self, **kwargs):
        return self.client.post(f"/expenses/{DENTIST}/paid", **kwargs)

    def test_a_change_with_no_token_is_refused_and_nothing_changes(self):
        before = self.expenses_path.read_text()

        response = self.paid(data={})

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.expenses_path.read_text(), before)

    def test_a_change_with_a_wrong_token_is_refused(self):
        self.token()          # a session exists, but we send something else

        response = self.paid(data={"csrf_token": "not-the-token"})

        self.assertEqual(response.status_code, 403)

    def test_a_token_from_another_session_is_refused(self):
        other = self.app.test_client()
        other.get("/expenses")
        stolen = other.get("/expenses").get_data(as_text=True).split('name="csrf_token" value="')[1].split('"')[0]
        self.token()          # this browser has its own session and token

        response = self.paid(data={"csrf_token": stolen})

        self.assertEqual(response.status_code, 403)

    def test_a_blank_token_never_matches_a_session_with_no_token(self):
        fresh = self.app.test_client()          # has never loaded a page

        response = fresh.post(f"/expenses/{DENTIST}/paid", data={"csrf_token": ""})

        self.assertEqual(response.status_code, 403)

    def test_the_right_token_is_accepted(self):
        response, _ = self.post(f"/expenses/{DENTIST}/paid")

        self.assertEqual(response.status_code, 302)

    def test_the_token_stays_the_same_within_a_session(self):
        self.assertEqual(self.token(), self.token())

    def test_each_session_gets_its_own_token(self):
        other = self.app.test_client()
        other_html = other.get("/expenses").get_data(as_text=True)

        self.assertNotIn(self.token(), other_html)

    def test_a_refused_request_gets_a_friendly_page_with_the_security_headers(self):
        response = self.paid(data={})

        self.assertIn("That Request Was Refused", response.get_data(as_text=True))
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

    def test_every_change_is_refused_without_a_token(self):
        for path in [
            f"/expenses/{DENTIST}/paid", f"/expenses/{DENTIST}/undo",
            f"/expenses/{DENTIST}/track", f"/expenses/{DENTIST}/delete",
            f"/expenses/{DENTIST}", "/expenses/new", "/expenses/start-tracking",
        ]:
            with self.subTest(path=path):
                self.assertEqual(self.client.post(path, data={}).status_code, 403)

    def test_changes_cannot_be_made_with_a_plain_link(self):
        for path in [
            f"/expenses/{DENTIST}/paid", f"/expenses/{DENTIST}/undo",
            f"/expenses/{DENTIST}/track", "/expenses/start-tracking",
        ]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 405)

    def test_a_change_from_a_foreign_host_is_refused_even_with_a_token(self):
        token = self.token()

        response = self.client.post(
            f"/expenses/{DENTIST}/paid", data={"csrf_token": token},
            headers={"Host": "evil.example"},
        )

        self.assertEqual(response.status_code, 400)

    def test_every_form_that_changes_something_carries_the_token(self):
        for path in ["/", "/expenses", f"/expenses/{DENTIST}", f"/expenses/{DENTIST}/delete", "/expenses/new"]:
            _, html = self.get_page(path)
            for form in forms(html):
                with self.subTest(path=path, action=form["action"]):
                    if form["method"] == "post":
                        self.assertIn("csrf_token", form["hidden"])

    def test_pages_that_only_show_things_have_no_state_changing_links(self):
        _, html = self.get_page("/")

        self.assertNotIn('href="/expenses/start-tracking"', html)
        self.assertNotIn("/paid\" href", html)


class TestSafeNext(unittest.TestCase):
    def test_a_path_on_this_site_is_allowed(self):
        self.assertEqual(safe_next("/expenses?group=card", "/"), "/expenses?group=card")

    def test_nothing_means_the_fallback(self):
        self.assertEqual(safe_next("", "/fallback"), "/fallback")

    def test_another_site_is_refused(self):
        for target in [
            "http://evil.example/", "https://evil.example", "//evil.example/x",
            "///evil.example", "/\\evil.example", "javascript:alert(1)", "evil.example",
        ]:
            with self.subTest(target=target):
                self.assertEqual(safe_next(target, "/ok"), "/ok")

    def test_line_breaks_cannot_be_smuggled_into_the_redirect(self):
        self.assertEqual(safe_next("/ok\r\nSet-Cookie: a=b", "/f"), "/f")
        self.assertEqual(safe_next("/ok\nX: y", "/f"), "/f")


if __name__ == "__main__":
    unittest.main()
