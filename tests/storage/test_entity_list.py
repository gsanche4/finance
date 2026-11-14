import unittest
from dataclasses import dataclass

from budget_planner.storage.entity_list import added, removed, replaced


@dataclass
class Item:
    id: int
    name: str


class TestAdded(unittest.TestCase):
    def test_returns_a_new_list_with_the_item_last(self):
        items = [Item(1, "a")]

        result = added(items, Item(2, "b"), "item")

        self.assertEqual([i.id for i in result], [1, 2])
        self.assertEqual(len(items), 1)

    def test_an_existing_id_is_rejected(self):
        with self.assertRaises(ValueError) as context:
            added([Item(1, "a")], Item(1, "other"), "item")

        self.assertIn("duplicate item id 1", str(context.exception))


class TestReplaced(unittest.TestCase):
    def test_swaps_the_item_with_the_same_id_and_keeps_the_order(self):
        items = [Item(1, "a"), Item(2, "b"), Item(3, "c")]

        result = replaced(items, Item(2, "B"), "item")

        self.assertEqual([i.name for i in result], ["a", "B", "c"])

    def test_does_not_change_the_list_it_is_given(self):
        items = [Item(1, "a")]

        replaced(items, Item(1, "A"), "item")

        self.assertEqual(items[0].name, "a")

    def test_an_unknown_id_is_rejected(self):
        with self.assertRaises(ValueError) as context:
            replaced([Item(1, "a")], Item(9, "z"), "item")

        self.assertIn("no item with id 9", str(context.exception))


class TestRemoved(unittest.TestCase):
    def test_leaves_out_only_the_item_with_that_id(self):
        result = removed([Item(1, "a"), Item(2, "b")], 1, "item")

        self.assertEqual([i.id for i in result], [2])

    def test_an_unknown_id_is_rejected(self):
        with self.assertRaises(ValueError):
            removed([Item(1, "a")], 9, "item")

    def test_removing_from_an_empty_list_is_rejected(self):
        with self.assertRaises(ValueError):
            removed([], 1, "item")


if __name__ == "__main__":
    unittest.main()
