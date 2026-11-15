import re
import unittest
from uuid import UUID

from budget_planner.domain.card import Card
from budget_planner.storage.card_csv import load_cards
from budget_planner.web.cards import card_rows, check_nickname

from tests.helpers import _create_expense
from tests.web.helpers import DENTIST, GYM, WebTestCase, forms, table_rows, visible_text

TRAVEL = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
HOME = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"


class TestCardRows(unittest.TestCase):
    def test_every_card_is_listed_by_nickname_with_its_expense_count(self):
        travel, home, spare = Card(nickname="travel"), Card(nickname="Home"), Card(nickname="Spare")
        expenses = [
            _create_expense(card_id=travel.id), _create_expense(card_id=travel.id),
            _create_expense(card_id=home.id), _create_expense(),
        ]

        rows = card_rows([home, spare, travel], expenses)

        self.assertEqual([(r.card.nickname, r.count) for r in rows],
                         [("Home", 1), ("Spare", 0), ("travel", 2)])

    def test_no_cards_gives_no_rows(self):
        self.assertEqual(card_rows([], []), [])


class TestCheckNickname(unittest.TestCase):
    def setUp(self):
        self.travel, self.home = Card(nickname="Travel"), Card(nickname="Home")

    def check(self, text, card_id=None):
        return check_nickname(text, [self.travel, self.home], card_id)

    def test_a_good_nickname_is_trimmed(self):
        self.assertEqual(self.check("  Fuel "), ("Fuel", ""))

    def test_blank_is_refused(self):
        self.assertEqual(self.check("  ")[1], "must not be blank")

    def test_a_taken_nickname_in_any_case_is_refused(self):
        self.assertIn("already exists", self.check("TRAVEL")[1])

    def test_a_card_may_keep_or_recase_its_own_nickname(self):
        self.assertEqual(self.check("travel", self.travel.id), ("travel", ""))

    def test_a_card_cannot_take_another_cards_nickname(self):
        self.assertIn("already exists", self.check("home", self.travel.id)[1])


class CardsTestCase(WebTestCase):
    def setUp(self):
        super().setUp()
        self.cards_path.write_text(
            f"id,nickname\n{TRAVEL},Travel card\n{HOME},Home card\n", encoding="utf-8"
        )

    def nicknames(self):
        return [c.nickname for c in load_cards(self.cards_path)]


class TestCardsPage(CardsTestCase):
    def test_it_lists_cards_with_counts_and_is_in_the_menu(self):
        self.post(f"/expenses/{DENTIST}/cell", {"field": "card_id", "value": TRAVEL})

        response, html = self.get_page("/cards")

        rows = table_rows(html, "cards-table")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([r["cells"][:2] for r in rows[1:] if "draft-row" not in r["class"]], [["Home Card", "0"], ["Travel Card", "1"]])
        self.assertIn('href="/cards"', html)

    def test_it_warns_never_to_type_a_card_number(self):
        _, html = self.get_page("/cards")

        self.assertIn("Never type a card number", visible_text(html))

    def test_it_says_when_there_are_no_cards(self):
        self.cards_path.write_text("id,nickname\n", encoding="utf-8")

        _, html = self.get_page("/cards")

        self.assertIn("No cards yet", html)

    def test_adding_a_card_saves_it_and_confirms(self):
        response, _ = self.post("/cards", {"nickname": "  Fuel card "})

        self.assertEqual(response.status_code, 302)
        self.assertIn("Fuel card", self.nicknames())
        self.assertIn("Added card Fuel card.", visible_text(self.follow(response)))

    def test_a_blank_or_taken_nickname_is_refused_beside_the_field(self):
        before = self.cards_path.read_text()

        for nickname, message in (("  ", "must not be blank"), ("HOME CARD", "already exists")):
            with self.subTest(nickname=nickname):
                response, html = self.post("/cards", {"nickname": nickname})
                note = re.search(r'id="draft-row"[^>]*>(.*?)</tr>', html, re.S).group(1)

                self.assertEqual(response.status_code, 400)
                self.assertIn(message, note)
        self.assertEqual(self.cards_path.read_text(), before)

    def test_adding_starts_from_a_button_that_opens_a_hidden_row_in_the_table(self):
        _, html = self.get_page("/cards")

        self.assertIn("+ Add card", visible_text(html))
        self.assertIn('id="draft-row" hidden', html)
        self.assertNotIn("Add a card", visible_text(html))

    def test_a_refused_nickname_comes_back_in_an_open_row_with_what_was_typed(self):
        _, html = self.post("/cards", {"nickname": "HOME CARD"})

        self.assertNotIn('id="draft-row" hidden', html)
        self.assertIn('value="HOME CARD"', html)

    def test_adding_needs_the_token(self):
        self.assertEqual(self.client.post("/cards", data={"nickname": "X"}).status_code, 403)


class TestRenameCard(CardsTestCase):
    def test_the_form_opens_with_the_current_nickname(self):
        _, html = self.get_page(f"/cards/{TRAVEL}")

        self.assertIn('value="Travel card"', html)

    def test_renaming_keeps_the_id_and_the_expenses_that_use_it(self):
        self.post(f"/expenses/{DENTIST}/cell", {"field": "card_id", "value": TRAVEL})

        self.post(f"/cards/{TRAVEL}", {"nickname": "Trip card"})

        card = next(c for c in load_cards(self.cards_path) if str(c.id) == TRAVEL)
        self.assertEqual(card.nickname, "Trip card")
        self.assertEqual(str(self.saved(DENTIST).card_id), TRAVEL)

    def test_a_nickname_another_card_has_is_refused(self):
        response, html = self.post(f"/cards/{TRAVEL}", {"nickname": "home card"})

        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", html)
        self.assertEqual(self.nicknames(), ["Travel card", "Home card"])

    def test_changing_only_the_case_of_its_own_name_is_fine(self):
        response, _ = self.post(f"/cards/{TRAVEL}", {"nickname": "TRAVEL CARD"})

        self.assertEqual(response.status_code, 302)

    def test_an_unknown_card_is_a_404(self):
        self.assertEqual(self.get_page("/cards/99999999-9999-4999-8999-999999999999")[0].status_code, 404)


class TestDeleteCard(CardsTestCase):
    def setUp(self):
        super().setUp()
        for expense_id in (DENTIST, GYM):
            self.post(f"/expenses/{expense_id}/cell", {"field": "card_id", "value": TRAVEL})

    def test_it_says_how_many_expenses_will_lose_the_card_and_deletes_nothing_yet(self):
        _, html = self.get_page(f"/cards/{TRAVEL}/delete")

        self.assertIn("2 expenses use this card", visible_text(html))
        self.assertEqual(len(load_cards(self.cards_path)), 2)

    def test_deleting_clears_the_card_from_its_expenses_first(self):
        response, _ = self.post(f"/cards/{TRAVEL}/delete")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.nicknames(), ["Home card"])
        self.assertIsNone(self.saved(DENTIST).card_id)
        self.assertIsNone(self.saved(GYM).card_id)
        self.assertIn("2 expenses now have no card", visible_text(self.follow(response)))

    def test_other_cards_and_their_expenses_are_untouched(self):
        self.post(f"/expenses/{DENTIST}/cell", {"field": "card_id", "value": HOME})

        self.post(f"/cards/{TRAVEL}/delete")

        self.assertEqual(str(self.saved(DENTIST).card_id), HOME)
        self.assertEqual(len(self.load()), 4)

    def test_a_card_with_no_expenses_is_deleted_too(self):
        self.post(f"/cards/{HOME}/delete")

        self.assertEqual(self.nicknames(), ["Travel card"])

    def test_it_needs_the_token_and_cannot_be_done_with_a_link(self):
        self.assertEqual(self.client.post(f"/cards/{TRAVEL}/delete").status_code, 403)
        self.get_page(f"/cards/{TRAVEL}/delete")

        self.assertEqual(len(load_cards(self.cards_path)), 2)


if __name__ == "__main__":
    unittest.main()
