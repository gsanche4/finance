from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.money import Money
from budget_planner.ui.money_text import dollars

MERCHANT_WIDTH = 20
CATEGORY_WIDTH = 15
AMOUNT_WIDTH = 12
DATE_WIDTH = 12
TABLE_WIDTH = MERCHANT_WIDTH + CATEGORY_WIDTH + AMOUNT_WIDTH + DATE_WIDTH + 3

RED = "\033[31m"
RESET = "\033[0m"
HIGHLIGHT_NOTE = "Red: due in the current pay window"


def _fit(text: str, width: int) -> str:
    if len(text) <= width:
        return text
    return text[:width - 1] + "…"


def _header_lines() -> list[str]:
    return [
        f"{'Merchant':<{MERCHANT_WIDTH}} {'Category':<{CATEGORY_WIDTH}} "
        f"{'Amount':>{AMOUNT_WIDTH}} {'Due Date':>{DATE_WIDTH}}",
        "-" * TABLE_WIDTH,
    ]


def _is_highlighted(
    occurrence: ExpenseOccurrence, highlight: DateRange | None, color: bool
) -> bool:
    return (
        color and highlight is not None
        and highlight.contains(occurrence.due_date)
    )


def _row(
    occurrence: ExpenseOccurrence,
    highlight: DateRange | None = None,
    color: bool = False
) -> str:
    expense = occurrence.expense
    due_date = occurrence.due_date.strftime('%m/%d/%y')
    text = (
        f"{_fit(expense.merchant, MERCHANT_WIDTH):<{MERCHANT_WIDTH}} "
        f"{_fit(expense.category, CATEGORY_WIDTH):<{CATEGORY_WIDTH}} "
        f"{dollars(expense.amount):>{AMOUNT_WIDTH}} "
        f"{due_date:>{DATE_WIDTH}}"
    )
    if _is_highlighted(occurrence, highlight, color):
        return f"{RED}{text}{RESET}"
    return text


def _total_lines(occurrences: list[ExpenseOccurrence]) -> list[str]:
    total_amount = sum(
        (occurrence.expense.amount for occurrence in occurrences),
        Money.zero()
    )
    label_width = MERCHANT_WIDTH + 1 + CATEGORY_WIDTH
    return [
        "-" * TABLE_WIDTH,
        f"{'Total':<{label_width}} {dollars(total_amount):>{AMOUNT_WIDTH}}",
    ]


def expense_table(
    expense_occurrences: list[ExpenseOccurrence],
    highlight: DateRange | None = None,
    color: bool = False
) -> str:
    """The rows as a table. With `color`, rows due inside `highlight` are red."""
    if not expense_occurrences:
        return "No expenses found."

    lines = _header_lines()
    lines.extend(
        _row(occurrence, highlight, color) for occurrence in expense_occurrences
    )
    lines.extend(_total_lines(expense_occurrences))
    if any(_is_highlighted(o, highlight, color) for o in expense_occurrences):
        lines.append(f"{RED}{HIGHLIGHT_NOTE}{RESET}")
    return "\n".join(lines)


def grouped_expense_table(
    groups: dict[str, list[ExpenseOccurrence]]
) -> str:
    """One table with a heading per group and a single grand total."""
    all_occurrences = [
        occurrence for group in groups.values() for occurrence in group
    ]
    if not all_occurrences:
        return "No expenses found."

    lines = _header_lines()
    for name, occurrences in groups.items():
        lines.append(f"[{_fit(name, TABLE_WIDTH - 2)}]")
        lines.extend(_row(occurrence) for occurrence in occurrences)
    lines.extend(_total_lines(all_occurrences))
    return "\n".join(lines)
