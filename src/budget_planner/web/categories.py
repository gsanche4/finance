"""What the Categories page shows and accepts (no Flask in here)."""

from dataclasses import dataclass
from datetime import date

from dateutil.relativedelta import relativedelta

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.money import Money
from budget_planner.domain.occurrences_in import occurrences_in
from budget_planner.domain.summary import summarize_by_category
from budget_planner.web.dashboard import CategoryRow


@dataclass(frozen=True)
class CategoriesView:
    month: DateRange
    rows: list[CategoryRow]
    total: Money
    earlier: date          # first day of the month before
    later: date            # first day of the month after


def parse_month(text: str, today: date) -> date | None:
    """The first day of "YYYY-MM"; blank means this month; None if it is not a month."""
    text = text.strip()
    if not text:
        return today.replace(day=1)
    try:
        year, month = text.split("-")
        if len(year) != 4 or len(month) != 2:
            return None
        return date(int(year), int(month), 1)
    except ValueError:
        return None


def categories_view(expenses: list[Expense], month_start: date) -> CategoriesView:
    """What each category costs in one calendar month, biggest first."""
    month = DateRange.month(month_start.year, month_start.month)
    summary = summarize_by_category(occurrences_in(expenses, month))
    return CategoriesView(
        month=month,
        rows=[CategoryRow(c.category, c.total, c.share) for c in summary.categories],
        total=summary.grand_total,
        earlier=month_start - relativedelta(months=1),
        later=month_start + relativedelta(months=1),
    )
