"""What the dashboard page shows, worked out from the data.

No Flask in here: this is plain logic that takes the loaded data and today's
date and returns what to display, so it can be tested without a web server.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from budget_planner.domain.confirmation import first_unconfirmed, is_overdue
from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.money import Money
from budget_planner.domain.next_occurrences import next_occurrences
from budget_planner.domain.occurrences_in import occurrences_in
from budget_planner.domain.pay_window import (
    PayWindow,
    check_dates,
    StillToPay,
    current_pay_window,
    still_to_pay,
)
from budget_planner.domain.paycheck import Paycheck
from budget_planner.domain.summary import summarize_by_category
from budget_planner.web.formatting import titled
from budget_planner.web.charts import Donut, category_slices, category_slots, donut


@dataclass(frozen=True)
class UpcomingRow:
    occurrence: ExpenseOccurrence
    overdue: bool
    in_window: bool   # due inside the current pay window
    tracked: bool     # missed payments are watched for this bill
    days_overdue: int = 0   # whole days past the due date (0 when not overdue)


@dataclass(frozen=True)
class CategoryRow:
    category: str
    total: Money
    share: Decimal   # percent of the month's total
    slot: int = 0    # chart colour (0 = the grey "Other")


@dataclass(frozen=True)
class PayWindowCard:
    """The current pay window, or the reason there is none."""

    window: PayWindow | None
    message: str = ""

    @property
    def first_day(self) -> date:
        return self.window.date_range.start

    @property
    def last_day(self) -> date:
        return self.window.date_range.end - timedelta(days=1)


@dataclass(frozen=True)
class DashboardView:
    today: date
    upcoming: list[UpcomingRow]
    upcoming_total: Money
    overdue_count: int
    untracked_count: int
    month: DateRange
    categories: list[CategoryRow]
    categories_total: Money
    category_donut: Donut | None
    pay_window: PayWindowCard
    still_to_pay: StillToPay | None   # None when there is no current pay window


def _pay_window_card(
    window: PayWindow | None, paychecks: list[Paycheck], today: date
) -> PayWindowCard:
    if window is not None:
        return PayWindowCard(window=window)

    dates = check_dates(paychecks)
    if not dates:
        return PayWindowCard(
            None, "No paychecks entered yet. Add one under Income."
        )
    if today < dates[0]:
        return PayWindowCard(
            None, f"Your first paycheck is on {dates[0]:%m/%d/%y}."
        )
    latest = max(d for d in dates if d <= today)
    return PayWindowCard(
        None,
        f"No paycheck covers today. The latest was on {latest:%m/%d/%y}; "
        "add the next one under Income.",
    )


def dashboard_view(
    expenses: list[Expense], paychecks: list[Paycheck], today: date
) -> DashboardView:
    window = current_pay_window(paychecks, expenses, today)
    window_range = window.date_range if window else None

    occurrences = next_occurrences(expenses, today)
    upcoming = [
        UpcomingRow(
            occurrence=occurrence,
            overdue=is_overdue(occurrence, today),
            in_window=(
                window_range is not None
                and window_range.contains(occurrence.due_date)
            ),
            tracked=occurrence.expense.paid_through is not None,
            days_overdue=max(0, (today - occurrence.due_date).days) if is_overdue(occurrence, today) else 0,
        )
        for occurrence in occurrences
    ]

    month = DateRange.month(today.year, today.month)
    summary = summarize_by_category(occurrences_in(expenses, month))

    slots = category_slots([e.category for e in expenses])
    rows = [
        CategoryRow(item.category, item.total, item.share, slots.get(item.category.casefold(), 0))
        for item in summary.categories
    ]
    slices = category_slices(
        [(titled(r.category), r.total.amount, r.share) for r in rows], slots
    )

    return DashboardView(
        today=today,
        upcoming=upcoming,
        upcoming_total=sum(
            (o.expense.amount for o in occurrences), Money.zero()
        ),
        overdue_count=sum(1 for row in upcoming if row.overdue),
        untracked_count=sum(
            1 for e in expenses
            if e.paid_through is None and first_unconfirmed(e, today) is not None
        ),
        month=month,
        categories=rows,
        categories_total=summary.grand_total,
        category_donut=donut(slices) if slices else None,
        pay_window=_pay_window_card(window, paychecks, today),
        still_to_pay=still_to_pay(window, expenses, today) if window else None,
    )
