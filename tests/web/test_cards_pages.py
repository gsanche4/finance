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

    def test_the_only_thing_it_ever_asks_for_is_a_nickname(self):
        _, html = self.get_page("/cards")

        names = re.findall(r'<input[^>]*name="([^"]+)"', html)
        self.assertEqual([n for n in names if n != "csrf_token"], ["nickname"])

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
    def rename(self, card_id, nickname):
        """What the table does when a name is edited: POST the new text as `value`."""
        return self.post(f"/cards/{card_id}", {"value": nickname})

    def test_each_name_in_the_table_is_ready_to_be_renamed_in_place(self):
        _, html = self.get_page("/cards")

        self.assertIn(f'data-url="/cards/{TRAVEL}"', html)
        self.assertIn('class="cell name-cell"', html)

    def test_there_is_no_separate_rename_page(self):
        self.assertEqual(self.get_page(f"/cards/{TRAVEL}")[0].status_code, 405)

    def test_renaming_keeps_the_id_and_the_expenses_that_use_it(self):
        self.post(f"/expenses/{DENTIST}/cell", {"field": "card_id", "value": TRAVEL})

        response, _ = self.rename(TRAVEL, "Trip card")

        card = next(c for c in load_cards(self.cards_path) if str(c.id) == TRAVEL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(card.nickname, "Trip card")
        self.assertEqual(str(self.saved(DENTIST).card_id), TRAVEL)

    def test_a_rename_is_confirmed_on_the_next_page(self):
        self.rename(TRAVEL, "Trip card")

        _, html = self.get_page("/cards")

        self.assertIn("Renamed card Travel card to Trip card.", visible_text(html))

    def test_a_nickname_another_card_has_is_refused(self):
        response, text = self.rename(TRAVEL, "home card")

        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", text)
        self.assertEqual(self.nicknames(), ["Travel card", "Home card"])

    def test_a_blank_nickname_is_refused(self):
        response, text = self.rename(TRAVEL, " ")

        self.assertEqual(response.status_code, 400)
        self.assertIn("must not be blank", text)

    def test_changing_only_the_case_of_its_own_name_is_fine(self):
        response, _ = self.rename(TRAVEL, "TRAVEL CARD")

        self.assertEqual(response.status_code, 200)

    def test_an_unknown_card_is_a_404(self):
        response, _ = self.rename("99999999-9999-4999-8999-999999999999", "x")

        self.assertEqual(response.status_code, 404)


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
