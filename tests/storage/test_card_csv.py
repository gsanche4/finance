import unittest
from uuid import UUID

from budget_planner.domain.card import Card
from budget_planner.storage.card_csv import (
    add_card,
    delete_card,
    load_cards,
    save_cards,
    update_card,
)
from budget_planner.storage.csv_io import CsvDataError

from tests.storage.helpers import CsvTestCase

HEADER = "id,nickname\n"
ID_1 = "11111111-1111-4111-8111-111111111111"
ID_2 = "22222222-2222-4222-8222-222222222222"


class CardCsvTestCase(CsvTestCase):
    file_name = "cards.csv"


class TestLoadCards(CardCsvTestCase):
    def test_missing_file_means_no_cards_yet(self):
        self.assertEqual(load_cards(self.path), [])

    def test_loads_id_and_nickname(self):
        self.write(HEADER + f"{ID_1},Travel card\n")

        card = load_cards(self.path)[0]

        self.assertEqual(card.id, UUID(ID_1))
        self.assertEqual(card.nickname, "Travel card")

    def test_keeps_the_order_of_the_file(self):
        self.write(HEADER + f"{ID_2},Second\n{ID_1},First\n")

        self.assertEqual(
            [c.nickname for c in load_cards(self.path)], ["Second", "First"]
        )

    def test_file_saved_by_excel_with_a_byte_order_mark_loads(self):
        self.write(HEADER + f"{ID_1},Travel\n", encoding="utf-8-sig")

        self.assertEqual(len(load_cards(self.path)), 1)

    def test_missing_column_names_the_column(self):
        self.write("id\n" + ID_1 + "\n")

        with self.assertRaises(CsvDataError) as context:
            load_cards(self.path)

        self.assertIn("nickname", str(context.exception))

    def test_blank_nickname_reports_the_line(self):
        self.write(HEADER + f"{ID_1},\n")

        with self.assertRaises(CsvDataError) as context:
            load_cards(self.path)

        self.assertIn("line 2", str(context.exception))

    def test_malformed_id_names_the_column(self):
        self.write(HEADER + "nope,Travel\n")

        with self.assertRaises(CsvDataError) as context:
            load_cards(self.path)

        self.assertIn("id", str(context.exception))

    def test_duplicate_id_reports_the_second_line(self):
        self.write(HEADER + f"{ID_1},One\n{ID_1},Two\n")

        with self.assertRaises(CsvDataError) as context:
            load_cards(self.path)

        self.assertIn("line 3", str(context.exception))
        self.assertIn("duplicate id", str(context.exception))

    def test_duplicate_nickname_ignores_case(self):
        self.write(HEADER + f"{ID_1},Travel\n{ID_2},TRAVEL\n")

        with self.assertRaises(CsvDataError) as context:
            load_cards(self.path)

        self.assertIn("duplicate nickname", str(context.exception))


class TestSaveCards(CardCsvTestCase):
    def test_saving_creates_the_file_when_it_does_not_exist(self):
        save_cards(self.path, [Card(nickname="Travel")])

        self.assertEqual(load_cards(self.path)[0].nickname, "Travel")

    def test_saved_cards_load_back_the_same(self):
        cards = [Card(nickname="One"), Card(nickname="Two")]

        save_cards(self.path, cards)

        loaded = load_cards(self.path)
        self.assertEqual(loaded, cards)
        self.assertEqual([c.nickname for c in loaded], ["One", "Two"])

    def test_no_temporary_files_are_left_behind(self):
        save_cards(self.path, [Card(nickname="One")])

        self.assertEqual([p.name for p in self.directory.iterdir()], ["cards.csv"])


class TestAddUpdateDelete(CardCsvTestCase):
    def setUp(self):
        super().setUp()
        self.write(HEADER + f"{ID_1},First\n{ID_2},Second\n")

    def test_add_appends_a_card(self):
        add_card(self.path, Card(nickname="Third"))

        self.assertEqual(
            [c.nickname for c in load_cards(self.path)],
            ["First", "Second", "Third"],
        )

    def test_add_works_when_there_is_no_file_yet(self):
        self.path.unlink()

        add_card(self.path, Card(nickname="First"))

        self.assertEqual(len(load_cards(self.path)), 1)

    def test_add_rejects_a_nickname_that_is_already_used_ignoring_case(self):
        before = self.read()

        with self.assertRaises(ValueError):
            add_card(self.path, Card(nickname="first"))

        self.assertEqual(self.read(), before)

    def test_add_rejects_an_existing_id(self):
        with self.assertRaises(ValueError):
            add_card(self.path, Card(id=UUID(ID_1), nickname="Other"))

    def test_update_renames_the_card_and_keeps_its_position(self):
        update_card(self.path, Card(id=UUID(ID_1), nickname="Renamed"))

        self.assertEqual(
            [c.nickname for c in load_cards(self.path)], ["Renamed", "Second"]
        )

    def test_update_may_keep_the_same_nickname_with_different_case(self):
        update_card(self.path, Card(id=UUID(ID_1), nickname="FIRST"))

        self.assertEqual(load_cards(self.path)[0].nickname, "FIRST")

    def test_update_rejects_a_nickname_used_by_another_card(self):
        before = self.read()

        with self.assertRaises(ValueError):
            update_card(self.path, Card(id=UUID(ID_1), nickname="Second"))

        self.assertEqual(self.read(), before)

    def test_update_with_an_unknown_id_is_rejected(self):
        with self.assertRaises(ValueError):
            update_card(self.path, Card(nickname="Ghost"))

    def test_delete_removes_only_that_card(self):
        delete_card(self.path, UUID(ID_1))

        self.assertEqual([c.nickname for c in load_cards(self.path)], ["Second"])

    def test_delete_with_an_unknown_id_is_rejected_and_changes_nothing(self):
        before = self.read()

        with self.assertRaises(ValueError):
            delete_card(self.path, UUID("33333333-3333-4333-8333-333333333333"))

        self.assertEqual(self.read(), before)
