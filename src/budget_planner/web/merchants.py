"""What the Merchants pages show and accept (no Flask in here)."""

from dataclasses import dataclass
from uuid import UUID

from budget_planner.domain.expense import Expense
from budget_planner.domain.merchant import Merchant, find_by_name


@dataclass(frozen=True)
class MerchantRow:
    merchant: Merchant
    count: int          # how many expenses use it


def merchant_rows(
    merchants: list[Merchant], expenses: list[Expense]
) -> list[MerchantRow]:
    """Every merchant with its number of expenses, by name."""
    counts: dict[UUID, int] = {}
    for expense in expenses:
        counts[expense.merchant_id] = counts.get(expense.merchant_id, 0) + 1
    rows = [MerchantRow(m, counts.get(m.id, 0)) for m in merchants]
    return sorted(rows, key=lambda row: row.merchant.name.casefold())


def check_merchant_name(
    name: str, merchants: list[Merchant], merchant_id: UUID
) -> tuple[str, str]:
    """(clean name, problem): the problem is blank when the name is fine."""
    name = name.strip()
    if not name:
        return name, "must not be blank"
    other = find_by_name(merchants, name)
    if other is not None and other.id != merchant_id:
        return name, (
            f"a merchant named {other.name!r} already exists. To combine them, "
            "delete one and choose the other to move its expenses to"
        )
    return name, ""


def move_targets(merchants: list[Merchant], merchant_id: UUID) -> list[Merchant]:
    """The merchants an expense can move to when this one is deleted."""
    others = [m for m in merchants if m.id != merchant_id]
    return sorted(others, key=lambda m: m.name.casefold())
