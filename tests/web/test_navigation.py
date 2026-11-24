import re

from tests.web.helpers import WebTestCase


def links(html, label):
    """The (text, href, is current page) of every link in the <nav aria-label=label>."""
    nav = re.search(rf'<nav[^>]*aria-label="{label}"[^>]*>(.*?)</nav>', html, re.S).group(1)
    return [
        (text.strip(), re.search(r'href="([^"]+)"', tag).group(1), "aria-current" in tag)
        for tag, text in re.findall(r'(<a[^>]*>)([^<]+)</a>', nav)
    ]


class TestMainMenu(WebTestCase):
    def test_the_menu_has_five_entries_in_order(self):
        _, html = self.get_page("/")

        self.assertEqual(
            [text for text, _, _ in links(html, "Main")],
            ["Dashboard", "Expenses", "Income", "Cash flow", "Manage"],
        )

    def test_manage_is_the_current_entry_on_each_page_under_it(self):
        for path in ("/categories", "/merchants", "/cards", "/jobs"):
            with self.subTest(path=path):
                _, html = self.get_page(path)
                current = [text for text, _, here in links(html, "Main") if here]
                self.assertEqual(current, ["Manage"])

    def test_the_manage_pages_share_one_tab_strip_that_marks_the_open_one(self):
        for path, label in (("/categories", "Categories"), ("/merchants", "Merchants"), ("/cards", "Cards"), ("/jobs", "Jobs")):
            with self.subTest(path=path):
                _, html = self.get_page(path)
                tabs = links(html, "Manage")
                self.assertEqual([t for t, _, _ in tabs], ["Categories", "Merchants", "Cards", "Jobs"])
                self.assertEqual([t for t, _, here in tabs if here], [label])

    def test_other_pages_do_not_highlight_manage(self):
        for path in ("/", "/expenses", "/income", "/forecast"):
            with self.subTest(path=path):
                _, html = self.get_page(path)
                self.assertNotIn("Manage", [t for t, _, here in links(html, "Main") if here])
