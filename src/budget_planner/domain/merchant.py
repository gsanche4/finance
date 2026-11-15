from dataclasses import dataclass, field, replace
from uuid import UUID, uuid4

from budget_planner.domain.expense import Expense


@dataclass(eq=False)
class Merchant:
    """Who a bill is paid to. Its icon is shared by every expense of the merchant.

    `icon` is the file name of a picture kept by the app (None = placeholder).
    """

    name: str
    id: UUID = field(default_factory=uuid4)
    icon: str | None = None

    def __post_init__(self):
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("merchant name must not be blank")

    # A merchant is the same merchant while its id is the same, even if renamed.
    def __eq__(self, other):
        if not isinstance(other, Merchant):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


def find_by_name(merchants: list[Merchant], name: str) -> Merchant | None:
    """The merchant with this name, ignoring case and surrounding spaces."""
    wanted = name.strip().casefold()
    for merchant in merchants:
        if merchant.name.casefold() == wanted:
            return merchant
    return None


def ensure_name_is_free(merchants: list[Merchant], merchant: Merchant) -> None:
    """Raise ValueError if another merchant already has this name (any case)."""
    other = find_by_name(merchants, merchant.name)
    if other is not None and other.id != merchant.id:
        raise ValueError(f"a merchant named {other.name!r} already exists")


def merchants_for(
    expenses: list[Expense], merchants: list[Merchant]
) -> tuple[list[Merchant], dict[UUID, UUID]]:
    """Work out which merchant each expense belongs to.

    Returns (merchants, links): `links` maps an expense id to a merchant id for
    every expense that has no merchant yet (or one that no longer exists).
    Expenses are matched to a merchant by name, ignoring case; a name with no
    merchant gets a new one, spelled as first seen. A merchant without an icon
    takes the first icon found among its expenses. Existing links are kept.
    """
    known_ids = {merchant.id for merchant in merchants}
    result = list(merchants)
    links: dict[UUID, UUID] = {}

    for expense in expenses:
        if expense.merchant_id in known_ids:
            continue
        if not expense.merchant:
            raise ValueError(
                f"expense {expense.id} points at a merchant that is not in "
                "merchants.csv and has no merchant name of its own"
            )
        merchant = find_by_name(result, expense.merchant)
        if merchant is None:
            merchant = Merchant(name=expense.merchant, icon=expense.icon)
            result.append(merchant)
        elif merchant.icon is None and expense.icon:
            index = result.index(merchant)
            merchant = result[index] = replace(merchant, icon=expense.icon)
        links[expense.id] = merchant.id

    return result, links


def with_merchant_details(
    expenses: list[Expense], merchants: list[Merchant]
) -> list[Expense]:
    """Each linked expense, showing its merchant's current name and icon.

    The merchant is the source of truth: an expense's own copy of the name and
    icon is replaced. An expense with no merchant is unchanged; one whose
    merchant is missing from the list shows "(unknown merchant)".
    """
    by_id = {merchant.id: merchant for merchant in merchants}
    return [
        replace(expense, merchant=by_id[expense.merchant_id].name,
                icon=by_id[expense.merchant_id].icon)
        if expense.merchant_id in by_id
        else replace(expense, merchant=expense.merchant or "(unknown merchant)")
        for expense in expenses
    ]
