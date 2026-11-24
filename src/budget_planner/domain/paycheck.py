from dataclasses import dataclass, field
from datetime import date
from uuid import UUID, uuid4
from budget_planner.domain.money import Money


def validate_paycheck_amount(amount: Money) -> None:
    if amount.amount <= 0:
        raise ValueError("a paycheck must be more than zero")


@dataclass(eq=False)
class Paycheck:
    """Money coming in: where it is from, the day it arrives, and the take-home amount."""

    source: str
    check_date: date
    amount: Money
    # Withheld from this check, for record keeping. `amount` is what you took
    # home, so these are already subtracted from it. Zero when not entered.
    federal_tax: Money = field(default_factory=Money.zero)
    state_tax: Money = field(default_factory=Money.zero)
    # Pay before anything was taken out, if entered. Other deductions (insurance,
    # Social Security...) are not tracked, so take-home plus the two taxes can be
    # less than this, never more.
    gross: Money | None = None
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self):
        self.source = self.source.strip()
        if not self.source:
            raise ValueError("paycheck source must not be blank")
        validate_paycheck_amount(self.amount)
        for tax in (self.federal_tax, self.state_tax):
            if tax.amount < 0:
                raise ValueError("a tax cannot be negative")
        if self.gross is not None and self.gross < self.amount + self.federal_tax + self.state_tax:
            raise ValueError("gross pay must be at least take home plus the taxes")

    @property
    def before_tax(self) -> Money:
        """The gross pay if entered, else take-home plus the federal and state tax."""
        if self.gross is not None:
            return self.gross
        return self.amount + self.federal_tax + self.state_tax

    @property
    def other_deductions(self) -> Money:
        """Everything else taken out: gross minus take-home and both taxes."""
        return self.before_tax - self.amount - self.federal_tax - self.state_tax

    # A paycheck is the same paycheck while its id is the same, even if edited.
    def __eq__(self, other):
        if not isinstance(other, Paycheck):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)
