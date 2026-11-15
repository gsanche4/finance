from pathlib import Path
from uuid import UUID
from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.storage.csv_io import (
    cell,
    line_error,
    parse_field,
    parse_required_date,
    parse_required_text,
    read_rows,
    write_rows,
)
from budget_planner.storage.entity_list import added, removed, replaced

PAYCHECK_COLUMNS = ("id", "source", "check_date", "amount")


_FIELD_PARSERS = {
    "id": UUID,
    "source": parse_required_text,
    "check_date": parse_required_date,
    "amount": Money.from_str,
}


def paycheck_row_errors(row: dict) -> dict[str, str]:
    """What is wrong with each field of a row, by column name (empty when fine).

    Checks every field on its own so a form can show all its mistakes at once.
    The rule that an amount must be above zero is checked when the Paycheck is
    built.
    """
    errors = {}
    for column, parse in _FIELD_PARSERS.items():
        try:
            parse_field(row, column, parse)
        except ValueError as error:
            errors[column] = str(error).removeprefix(f"{column}: ")
    return errors


def parse_paycheck_row(row: dict) -> Paycheck:
    return Paycheck(
        id=parse_field(row, "id", UUID),
        source=cell(row, "source"),
        check_date=parse_field(row, "check_date", parse_required_date),
        amount=parse_field(row, "amount", Money.from_str),
    )


def paycheck_to_row(paycheck: Paycheck) -> dict[str, str]:
    """The text form of a paycheck, using the CSV column names."""
    return {
        "id": str(paycheck.id),
        "source": paycheck.source,
        "check_date": paycheck.check_date.isoformat(),
        "amount": format(paycheck.amount, "f"),
    }


def load_paychecks(csv_path) -> list[Paycheck]:
    """The saved paychecks. A missing file just means none entered yet."""
    if not Path(csv_path).exists():
        return []

    paychecks = []
    seen_ids = set()
    for line_number, row in read_rows(csv_path, PAYCHECK_COLUMNS):
        try:
            paycheck = parse_paycheck_row(row)
        except ValueError as error:
            raise line_error(csv_path, line_number, error) from error

        if paycheck.id in seen_ids:
            raise line_error(
                csv_path, line_number, f"duplicate id {paycheck.id}"
            )
        seen_ids.add(paycheck.id)
        paychecks.append(paycheck)

    return paychecks


def save_paychecks(csv_path, paychecks: list[Paycheck]) -> None:
    write_rows(
        csv_path,
        PAYCHECK_COLUMNS,
        (paycheck_to_row(paycheck) for paycheck in paychecks),
    )


def add_paycheck(csv_path, paycheck: Paycheck) -> None:
    paychecks = load_paychecks(csv_path)
    save_paychecks(csv_path, added(paychecks, paycheck, "paycheck"))


def update_paycheck(csv_path, paycheck: Paycheck) -> None:
    """Replace the saved paycheck that has the same id."""
    paychecks = load_paychecks(csv_path)
    save_paychecks(csv_path, replaced(paychecks, paycheck, "paycheck"))


def delete_paycheck(csv_path, paycheck_id: UUID) -> None:
    paychecks = load_paychecks(csv_path)
    save_paychecks(csv_path, removed(paychecks, paycheck_id, "paycheck"))
