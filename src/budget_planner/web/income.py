"""What the Income pages show and accept (no Flask in here)."""

from collections.abc import Mapping
from uuid import UUID, uuid4

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck, validate_paycheck_amount
from budget_planner.storage.paycheck_csv import (
    paycheck_row_errors,
    paycheck_to_row,
    parse_paycheck_row,
)

FORM_FIELDS = ("source", "check_date", "amount")


def newest_first(paychecks: list[Paycheck]) -> list[Paycheck]:
    """Latest check date first; paychecks on the same day by source."""
    by_source = sorted(paychecks, key=lambda p: p.source.casefold())
    return sorted(by_source, key=lambda p: p.check_date, reverse=True)


def blank_form_values() -> dict[str, str]:
    return {name: "" for name in FORM_FIELDS}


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
    if errors:
        return None, errors, values
    try:
        return parse_paycheck_row(row), {}, values
    except ValueError as error:       # the amount must be above zero
        return None, {"amount": str(error)}, values
