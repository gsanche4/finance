from dataclasses import dataclass, field
from datetime import date
from uuid import UUID, uuid4
from budget_planner.domain.money import Money


def validate_paycheck_amount(amount: Money) -> None:
    if amount.amount <= 0:
        raise ValueError("a paycheck must be more than zero")


@dataclass(eq=False)
class Paycheck:
    """Money coming in: where it is from, the day it arrives, and the amount."""

    source: str
    check_date: date
    amount: Money
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self):
        self.source = self.source.strip()
        if not self.source:
            raise ValueError("paycheck source must not be blank")
        validate_paycheck_amount(self.amount)

    # A paycheck is the same paycheck while its id is the same, even if edited.
    def __eq__(self, other):
        if not isinstance(other, Paycheck):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)
