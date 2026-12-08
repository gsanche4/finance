"""What the Income pages show and accept (no Flask in here)."""

from collections.abc import Mapping
from uuid import UUID, uuid4

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck, validate_paycheck_amount
from budget_planner.domain.income_summary import summarize_income
from budget_planner.web.charts import Column, ColumnChart, Series, column_chart
from budget_planner.web.formatting import dollars
from budget_planner.storage.paycheck_csv import (
    paycheck_row_errors,
    paycheck_to_row,
    parse_paycheck_row,
)

FORM_FIELDS = ("source", "check_date", "amount", "federal_tax", "state_tax", "gross")
TAX_FIELDS = ("federal_tax", "state_tax")


def newest_first(paychecks: list[Paycheck]) -> list[Paycheck]:
    """Latest check date first; paychecks on the same day by source."""
    by_source = sorted(paychecks, key=lambda p: p.source.casefold())
    return sorted(by_source, key=lambda p: p.check_date, reverse=True)


def form_values_for(paycheck: Paycheck) -> dict[str, str]:
    row = paycheck_to_row(paycheck)
    return {name: row[name] for name in FORM_FIELDS}


def check_form(
    form: Mapping[str, str], paycheck_id: UUID | None = None
) -> tuple[Paycheck | None, dict[str, str], dict[str, str]]:
    """Turn submitted form text into a Paycheck: (paycheck, errors, values).

    `paycheck` is None when something is wrong; `errors` maps each field to
    its message and `values` is the text to show again.
    """
    values = {name: form.get(name, "").strip() for name in FORM_FIELDS}
    row = {"id": str(paycheck_id or uuid4()), **values}

    errors = paycheck_row_errors(row)
    if "amount" not in errors:        # so a zero amount shows up with the other mistakes
        try:
            validate_paycheck_amount(Money.from_str(values["amount"]))
        except ValueError as error:
            errors["amount"] = str(error)
    for name in TAX_FIELDS:            # a tax is optional, but never below zero
        if name not in errors and values[name]:
            if Money.from_str(values[name]).amount < 0:
                errors[name] = "a tax cannot be negative"
    if "gross" not in errors and values["gross"]:
        if Money.from_str(values["gross"]).amount <= 0:
            errors["gross"] = "gross pay must be more than zero"
    if errors:
        return None, errors, values
    try:
        return parse_paycheck_row(row), {}, values
    except ValueError as error:       # the amount above zero, or gross below take home plus taxes
        field = "gross" if str(error).startswith("gross") else "amount"
        return None, {field: str(error)}, values


CELL_FIELDS = FORM_FIELDS
FIELD_LABELS = {
    "source": "Source", "check_date": "Check date", "amount": "Take home",
    "federal_tax": "Federal tax", "state_tax": "State tax", "gross": "Gross",
}


def describe_errors(errors: dict[str, str]) -> str:
    """One line naming each problem, for a cell or a new row that has no room beside the field."""
    return "; ".join(f"{FIELD_LABELS.get(name, name)}: {problem}" for name, problem in errors.items())


def edit_cell(
    paycheck: Paycheck, field: str, value: str
) -> tuple[Paycheck | None, str]:
    """Change one field of a paycheck: (new paycheck, "") or (None, problem).

    Goes through the same checks as the form, so a cell can never hold what
    the form would refuse.
    """
    if field not in CELL_FIELDS:
        return None, "that column cannot be edited"
    values = form_values_for(paycheck)
    values[field] = value
    updated, errors, _ = check_form(values, paycheck.id)
    if updated is None:
        return None, errors.get(field) or describe_errors(errors)
    return updated, ""


TAKE_HOME = Series("Take home", slot=1)
MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def income_trend_chart(paychecks: list[Paycheck], year: int) -> ColumnChart | None:
    """Take-home for each month of `year` (paychecks are the entered ones of that year).

    A month with no paycheck is an empty slot, so a gap in what you entered shows
    as a gap. The hover text gives the month's gross and what was taken out.
    """
    if not paychecks:
        return None
    columns = []
    for month, name in enumerate(MONTH_NAMES, start=1):
        in_month = [p for p in paychecks if p.check_date.month == month]
        totals = summarize_income(in_month)
        tip = [f"{name} {year}", f"Take home {dollars(totals.take_home)}"]
        if in_month:
            tip += [
                f"Gross {dollars(totals.before_tax)}",
                f"Federal {dollars(totals.federal_tax)}",
                f"State {dollars(totals.state_tax)}",
                f"Other {dollars(totals.other_deductions)}",
            ]
        columns.append(Column(name, [totals.take_home.amount], tip))
    return column_chart(columns, [TAKE_HOME], height=130)     # half height: it sits above a table

