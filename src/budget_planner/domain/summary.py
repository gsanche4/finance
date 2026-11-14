from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.grouping import group_by
from budget_planner.domain.money import Money

_ONE_DECIMAL = Decimal("0.1")
_HUNDRED = Decimal(100)


@dataclass(frozen=True)
class CategoryTotal:
    category: str
    total: Money
    share: Decimal  # percent of the grand total, to one decimal place


@dataclass(frozen=True)
class CategorySummary:
    categories: list[CategoryTotal]
    grand_total: Money


def _percent(part: Money, whole: Money) -> Decimal:
    if whole.amount == 0:
        return Decimal("0.0")
    percent = part.amount / whole.amount * _HUNDRED
    return percent.quantize(_ONE_DECIMAL, rounding=ROUND_HALF_UP)


def summarize_by_category(
    occurrences: list[ExpenseOccurrence]
) -> CategorySummary:
    """Total per category and each category's share of everything.

    Biggest category first (ties alphabetical). Shares are rounded to one
    decimal place, so they can add up to a hair over or under 100.
    """
    groups = group_by(occurrences, key=lambda o: o.expense.category)
    totals = {
        category: sum((o.expense.amount for o in group), Money.zero())
        for category, group in groups.items()
    }
    grand_total = sum(totals.values(), Money.zero())

    categories = [
        CategoryTotal(category, total, _percent(total, grand_total))
        for category, total in totals.items()
    ]
    categories.sort(key=lambda item: (-item.total.amount, item.category))
    return CategorySummary(categories=categories, grand_total=grand_total)
