from datetime import date
from budget_planner.domain.expense import Expense

_LABEL_WIDTH = 11


def _line(label: str, value: str) -> str:
    return f"{label + ':':<{_LABEL_WIDTH}} {value}"


def _show_date(value: date | None, when_missing: str) -> str:
    if value is None:
        return when_missing
    return value.strftime("%m/%d/%y")


def expense_detail(
    expense: Expense,
    next_due_date: date | None,
    card_label: str
) -> str:
    """Everything about one expense, as text."""
    title = expense.merchant
    if expense.description:
        title = f"{expense.merchant} - {expense.description}"

    return "\n".join([
        title,
        "-" * len(title),
        _line("Category", expense.category),
        _line("Amount", f"${expense.amount:,.2f}"),
        _line("Frequency", expense.frequency.value),
        _line("First due", _show_date(expense.start_date, "")),
        _line("Last due", _show_date(expense.end_date, "never")),
        _line("Next due", _show_date(next_due_date, "none (ended)")),
        _line("Card", card_label),
    ])
