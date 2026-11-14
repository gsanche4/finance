from datetime import date
from budget_planner.domain.confirmation import is_overdue
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.ui.money_text import dollars

_LABEL_WIDTH = 13


def _line(label: str, value: str) -> str:
    return f"{label + ':':<{_LABEL_WIDTH}} {value}"


def _show_date(value: date | None, when_missing: str) -> str:
    if value is None:
        return when_missing
    return value.strftime("%m/%d/%y")


def expense_detail(
    expense: Expense,
    next_due_date: date | None,
    card_label: str,
    today: date | None = None
) -> str:
    """Everything about one expense, as text."""
    next_due = _show_date(next_due_date, "none (ended)")
    if (
        today is not None and next_due_date is not None
        and is_overdue(ExpenseOccurrence(expense, next_due_date), today)
    ):
        next_due += "  OVERDUE"
    last_due = expense.end_date
    if not expense.frequency.repeats:
        last_due = expense.start_date
    title = expense.merchant
    if expense.description:
        title = f"{expense.merchant} - {expense.description}"

    return "\n".join([
        title,
        "-" * len(title),
        _line("Category", expense.category),
        _line("Amount", dollars(expense.amount)),
        _line("Frequency", expense.frequency.value),
        _line("First due", _show_date(expense.start_date, "")),
        _line("Last due", _show_date(last_due, "never")),
        _line("Next due", next_due),
        _line("Paid through", _show_date(expense.paid_through, "none confirmed yet")),
        _line("Card", card_label),
    ])
