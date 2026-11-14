import unittest
from dataclasses import replace
from uuid import uuid4

from budget_planner.domain.card import (
    NO_CARD,
    UNKNOWN_CARD,
    Card,
    card_label,
    ensure_nickname_is_free,
)


class TestNickname(unittest.TestCase):
    def test_surrounding_whitespace_is_removed(self):
        self.assertEqual(Card(nickname="  Travel card ").nickname, "Travel card")

    def test_blank_nickname_is_rejected(self):
        for nickname in ["", "   "]:
            with self.subTest(nickname=nickname):
                with self.assertRaises(ValueError):
                    Card(nickname=nickname)

    def test_digits_in_a_nickname_are_fine(self):
        for nickname in ["Chase 1234", "Card 2", "Visa ending 0042"]:
            with self.subTest(nickname=nickname):
                self.assertEqual(Card(nickname=nickname).nickname, nickname)


class TestEquality(unittest.TestCase):
    def test_same_id_is_equal_even_if_renamed(self):
        card = Card(nickname="Travel")

        self.assertEqual(card, replace(card, nickname="Holiday"))

    def test_different_id_is_not_equal_even_with_the_same_nickname(self):
        self.assertNotEqual(Card(nickname="Travel"), Card(nickname="Travel"))

    def test_other_types_are_not_equal(self):
        self.assertNotEqual(Card(nickname="Travel"), "Travel")

    def test_cards_with_the_same_id_count_once_in_a_set(self):
        card = Card(nickname="Travel")

        self.assertEqual(len({card, replace(card, nickname="Holiday")}), 1)

    def test_rename_through_replace_still_checks_the_nickname(self):
        with self.assertRaises(ValueError):
            replace(Card(nickname="Travel"), nickname="")


class TestCardLabel(unittest.TestCase):
    def test_known_card_returns_its_nickname(self):
        card = Card(nickname="Travel")

        self.assertEqual(card_label(card.id, [card]), "Travel")

    def test_no_card_returns_the_no_card_label(self):
        self.assertEqual(card_label(None, [Card(nickname="Travel")]), NO_CARD)

    def test_id_with_no_matching_card_returns_the_unknown_label(self):
        self.assertEqual(card_label(uuid4(), [Card(nickname="Travel")]), UNKNOWN_CARD)


class TestEnsureNicknameIsFree(unittest.TestCase):
    def setUp(self):
        self.existing = Card(nickname="Travel")

    def test_unused_nickname_is_accepted(self):
        ensure_nickname_is_free([self.existing], Card(nickname="Everyday"))

    def test_used_nickname_is_rejected_ignoring_case(self):
        with self.assertRaises(ValueError):
            ensure_nickname_is_free([self.existing], Card(nickname="TRAVEL"))

    def test_a_card_may_keep_or_recase_its_own_nickname(self):
        renamed = replace(self.existing, nickname="TRAVEL")

        ensure_nickname_is_free([self.existing], renamed)

    def test_empty_list_accepts_anything(self):
        ensure_nickname_is_free([], Card(nickname="Travel"))

