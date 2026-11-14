from enum import Enum
from budget_planner.domain.card import Card, card_label
from budget_planner.domain.expense import Expense
from budget_planner.domain.grouping import group_by
from budget_planner.domain.next_occurrences import next_occurrences
from budget_planner.ui.expense_table import (
    expense_table,
    grouped_expense_table,
)
from datetime import date


class Grouping(Enum):
    NONE = "none"
    CATEGORY = "category"
    CARD = "card"


def view_expenses(
    expenses: list[Expense],
    today: date,
    cards: list[Card] | None = None,
    grouping: Grouping = Grouping.NONE
) -> None:
    cards = cards or []
    occurrences = next_occurrences(expenses=expenses, today=today)

    if grouping == Grouping.CATEGORY:
        groups = group_by(occurrences, key=lambda o: o.expense.category)
    elif grouping == Grouping.CARD:
        groups = group_by(
            occurrences,
            key=lambda o: card_label(o.expense.card_id, cards),
        )
    else:
        print(expense_table(occurrences, today=today))
        return
    print(grouped_expense_table(groups, today=today))
