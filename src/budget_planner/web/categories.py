"""What the Categories pages show and accept (no Flask in here)."""

from budget_planner.domain.category import CategoryCount, same_category


def check_category_name(
    name: str, others: list[str]
) -> tuple[str, str]:
    """(clean name, problem): the problem is blank when the name is fine.

    `others` are the names of the other categories (not the one being renamed).
    """
    name = name.strip()
    if not name:
        return name, "must not be blank"
    clash = next((o for o in others if same_category(o, name)), None)
    if clash is not None:
        return name, (
            f"a category named {clash!r} already exists. To combine them, "
            "delete one and choose the other to move its expenses to"
        )
    return name, ""


def find_category(rows: list[CategoryCount], name: str) -> CategoryCount | None:
    return next((row for row in rows if same_category(row.name, name)), None)


def move_targets(rows: list[CategoryCount], name: str) -> list[CategoryCount]:
    """The categories expenses can move to when this one is deleted."""
    return [row for row in rows if not same_category(row.name, name)]
