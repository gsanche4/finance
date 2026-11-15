from dataclasses import dataclass, field
from datetime import date
from uuid import UUID, uuid4
from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency


@dataclass(eq=False)
class Expense:
    start_date: date
    end_date: date | None
    frequency: PaymentFrequency
    category: str
    merchant: str
    description: str | None
    amount: Money
    id: UUID = field(default_factory=uuid4)
    card_id: UUID | None = None
    # The last due date confirmed as paid. Blank means nothing is overdue:
    # the expense is treated as up to date as of today. A date before
    # start_date means "nothing paid yet, keep track" (for a bill already past due).
    paid_through: date | None = None
    # File name of the picture shown beside the name (None = placeholder).
    icon: str | None = None
    # The merchant this is paid to (see merchant.py); None until linked.
    merchant_id: UUID | None = None

    def __post_init__(self):
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date")

    # An expense is the same expense while its id is the same, even after
    # its amount or dates are edited.
    def __eq__(self, other):
        if not isinstance(other, Expense):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)
