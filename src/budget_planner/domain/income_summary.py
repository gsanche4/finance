from dataclasses import dataclass
from datetime import date

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck


@dataclass(frozen=True)
class IncomeSummary:
    """What entered paychecks add up to: before tax, the two taxes, take-home."""

    count: int
    before_tax: Money
    federal_tax: Money
    state_tax: Money
    other_deductions: Money
    take_home: Money


def summarize_income(paychecks: list[Paycheck]) -> IncomeSummary:
    zero = Money.zero()
    return IncomeSummary(
        count=len(paychecks),
        before_tax=sum((p.before_tax for p in paychecks), zero),
        federal_tax=sum((p.federal_tax for p in paychecks), zero),
        state_tax=sum((p.state_tax for p in paychecks), zero),
        other_deductions=sum((p.other_deductions for p in paychecks), zero),
        take_home=sum((p.amount for p in paychecks), zero),
    )


@dataclass(frozen=True)
class SourceIncome:
    """One source of income (a job, a side gig) and what its paychecks add up to."""

    source: str
    totals: IncomeSummary


def summarize_by_source(paychecks: list[Paycheck]) -> list[SourceIncome]:
    """One row per source, ignoring capitals ("Cafe" = "cafe"), biggest gross first.

    A source is shown as spelled on its newest paycheck.
    """
    groups: dict[str, list[Paycheck]] = {}
    for paycheck in sorted(paychecks, key=lambda p: p.check_date, reverse=True):
        groups.setdefault(paycheck.source.casefold(), []).append(paycheck)
    rows = [
        SourceIncome(source=checks[0].source, totals=summarize_income(checks))
        for checks in groups.values()
    ]
    return sorted(rows, key=lambda r: (-r.totals.before_tax.amount, r.source.casefold()))


def known_sources(paychecks: list[Paycheck]) -> list[str]:
    """Every source already used, once each, A to Z, for suggestions when typing one."""
    newest_spelling: dict[str, str] = {}
    for paycheck in sorted(paychecks, key=lambda p: p.check_date):
        newest_spelling[paycheck.source.casefold()] = paycheck.source
    return sorted(newest_spelling.values(), key=str.casefold)


def paychecks_in_year(paychecks: list[Paycheck], year: int) -> list[Paycheck]:
    """Paychecks whose check date is in the calendar year."""
    return [p for p in paychecks if p.check_date.year == year]


def years_with_paychecks(paychecks: list[Paycheck], today: date) -> list[int]:
    """Each year that has a paycheck, plus this one, newest first."""
    return sorted({p.check_date.year for p in paychecks} | {today.year}, reverse=True)
