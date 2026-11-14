from dataclasses import dataclass, field
from datetime import date
from budget_planner.domain.confirmation import overdue_occurrences
from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.money import Money
from budget_planner.domain.occurrences_in import occurrences_in
from budget_planner.domain.pay_window import check_dates, pay_window
from budget_planner.domain.paycheck import Paycheck


@dataclass(frozen=True)
class ForecastRow:
    """Money in and money out over one period."""

    date_range: DateRange
    income: Money
    expenses: Money

    @property
    def net(self) -> Money:
        """Income minus expenses; negative when the bills outweigh the pay."""
        return self.income - self.expenses


@dataclass(frozen=True)
class Forecast:
    rows: list[ForecastRow]
    # Unpaid bills from before the forecast that no row covers. They are
    # still owed, so the totals include them.
    overdue: Money = field(default_factory=Money.zero)

    @property
    def total_income(self) -> Money:
        return sum((row.income for row in self.rows), Money.zero())

    @property
    def total_expenses(self) -> Money:
        rows_total = sum((row.expenses for row in self.rows), Money.zero())
        return rows_total + self.overdue

    @property
    def total_net(self) -> Money:
        return self.total_income - self.total_expenses


def _row_for(
    date_range: DateRange,
    expenses: list[Expense],
    paychecks: list[Paycheck]
) -> ForecastRow:
    income = sum(
        (p.amount for p in paychecks if date_range.contains(p.check_date)),
        Money.zero(),
    )
    spent = sum(
        (o.expense.amount for o in occurrences_in(expenses, date_range)),
        Money.zero(),
    )
    return ForecastRow(date_range=date_range, income=income, expenses=spent)


def _overdue_outside(
    expenses: list[Expense],
    ranges: list[DateRange],
    today: date | None
) -> Money:
    """Overdue bills that no row's period already counts."""
    if today is None:
        return Money.zero()
    total = Money.zero()
    for expense in expenses:
        for occurrence in overdue_occurrences(expense, today):
            if not any(r.contains(occurrence.due_date) for r in ranges):
                total = total + occurrence.expense.amount
    return total


def forecast_by_month(
    expenses: list[Expense],
    paychecks: list[Paycheck],
    date_range: DateRange,
    today: date | None = None
) -> Forecast:
    """One row per calendar month in the range.

    The first and last months are partial when the range starts or ends
    inside them. Income counts only paychecks that have been entered. Pass
    `today` to include unpaid overdue bills as a separate amount.
    """
    pieces = date_range.calendar_months()
    return Forecast(
        rows=[_row_for(piece, expenses, paychecks) for piece in pieces],
        overdue=_overdue_outside(expenses, pieces, today),
    )


def forecast_by_check(
    expenses: list[Expense],
    paychecks: list[Paycheck],
    date_range: DateRange,
    today: date | None = None
) -> Forecast:
    """One row per pay window that overlaps the range.

    Windows are whole, never cut at the range's edges, so each row is the
    real income and bills of one pay period. Only entered paychecks start
    windows, so periods beyond your last paycheck do not appear. Pass
    `today` to include unpaid overdue bills as a separate amount.
    """
    if date_range.days == 0:
        return Forecast(rows=[])

    rows = []
    for check_date in check_dates(paychecks):
        window = pay_window(check_date, paychecks, expenses)
        overlaps = (
            window.date_range.start < date_range.end
            and window.date_range.end > date_range.start
        )
        if overlaps:
            rows.append(ForecastRow(
                date_range=window.date_range,
                income=window.income,
                expenses=window.expenses_total,
            ))
    return Forecast(
        rows=rows,
        overdue=_overdue_outside(expenses, [r.date_range for r in rows], today),
    )
