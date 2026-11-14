"""Add, replace and remove items that have an `id`, in a list.

The saving and loading stay in each storage module; these only change the
list, and say what went wrong with a ValueError.
"""


def added(items: list, item, kind: str) -> list:
    if any(other.id == item.id for other in items):
        raise ValueError(f"duplicate {kind} id {item.id}")
    return [*items, item]


def replaced(items: list, item, kind: str) -> list:
    """`items` with the one that has the same id swapped for `item`."""
    for index, other in enumerate(items):
        if other.id == item.id:
            return [*items[:index], item, *items[index + 1:]]
    raise ValueError(f"no {kind} with id {item.id}")


def removed(items: list, item_id, kind: str) -> list:
    remaining = [item for item in items if item.id != item_id]
    if len(remaining) == len(items):
        raise ValueError(f"no {kind} with id {item_id}")
    return remaining
