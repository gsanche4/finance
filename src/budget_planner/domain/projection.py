"""Expected paychecks of your jobs.

A salaried job expects every check ("salary"). For an hourly one it is worked
out from shifts.

For each check date of a job there are three possible answers, in this order:
a paycheck you entered (it wins), the shifts scheduled in that pay period
("scheduled"), or, for a pay period that has not ended and has no shifts yet,
an estimate: the hours you set on the job (`estimated_hours`), or when none is
set, your average of recent finished periods. A job's last day (`end_date`) stops
the estimates. Amounts are take-home (after the
job's estimated tax).
"""

from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from uuid import UUID, uuid5

from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.domain.shift import Shift
from budget_planner.domain.wages import gross_pay, period_pay, take_home_pay

# An entered paycheck counts as this job's check when its date is this close
# to the computed one (a holiday can move payday by a day or two).
MATCH_DAYS = 3
# The average looks at this many of the most recent finished periods that had shifts.
HISTORY_PERIODS = 6


class Basis(Enum):
    SCHEDULED = "scheduled"
    ESTIMATED = "estimated"
    SALARY = "salary"


@dataclass(frozen=True)
class ExpectedCheck:
    job: Job
    check_date: date
    basis: Basis
    paid_minutes: int
    gross: Money
    take_home: Money

    @property
    def paycheck(self) -> Paycheck:
        """The same thing as a Paycheck, so pay windows and forecasts can use it unchanged."""
        return Paycheck(
            source=f"{self.job.name} ({self.basis.value})",
            check_date=self.check_date,
            amount=self.take_home,
            id=_expected_id(self.job.id, self.check_date),
        )


def _expected_id(job_id: UUID, check_date: date) -> UUID:
    return uuid5(job_id, check_date.isoformat())


def average_paid_minutes(
    job: Job, shifts: list[Shift], today: date, periods: int = HISTORY_PERIODS
) -> int | None:
    """Average paid minutes of the last `periods` finished pay periods that had shifts.

    None when no finished period has any. Periods with no shifts are left out,
    so a quiet fortnight does not drag the estimate down.
    """
    first_open = job.calendar.period_number(today)
    if job.is_salaried or first_open < 0:
        return None
    totals = []
    for n in range(first_open - 1, -1, -1):
        minutes = period_pay(job, shifts, job.check_date(n)).paid_minutes
        if minutes > 0:
            totals.append(minutes)
        if len(totals) == periods:
            break
    if not totals:
        return None
    return round(sum(totals) / len(totals))


def estimate_minutes(job: Job, shifts: list[Shift], today: date, average: int | None = None) -> int | None:
    """Paid minutes to expect in a period with no shifts: the job's own number, else the average.

    A number set on the job always wins, even with no history yet. `average`
    is average_paid_minutes (worked out when not given); None means no estimate.
    """
    if job.estimated_hours is not None:
        return round(job.estimated_hours * 60)
    return average if average is not None else average_paid_minutes(job, shifts, today)


def is_entered(job: Job, check_date: date, paychecks: list[Paycheck]) -> bool:
    """Has a paycheck from this job been entered for (about) this check date?"""
    return any(
        p.source.casefold() == job.name.casefold()
        and abs((p.check_date - check_date).days) <= MATCH_DAYS
        for p in paychecks
    )


def expected_check(
    job: Job, shifts: list[Shift], today: date, check_date: date,
    average: int | None = None,
) -> ExpectedCheck | None:
    """What one check should be, ignoring entered paychecks; None when nothing is expected.

    `average` is average_paid_minutes (worked out when not given); a job's own
    `estimated_hours` is used instead when it has one. An estimate for the
    period holding the job's last day covers only the days up to it, and
    nothing is expected for a period that starts after it.
    """
    pay = period_pay(job, shifts, check_date)
    if job.is_salaried:
        basis, minutes = Basis.SALARY, 0
    elif pay.paid_minutes > 0:
        basis, minutes = Basis.SCHEDULED, pay.paid_minutes
    else:
        if pay.date_range.end <= today:       # a finished period with no shifts: nothing was worked
            return None
        days = job.employed_days(pay.date_range)
        minutes = estimate_minutes(job, shifts, today, average) if days else None
        if minutes:
            minutes = round(minutes * days / pay.date_range.days)
        if not minutes:
            return None
        basis = Basis.ESTIMATED
    gross = pay.gross if job.is_salaried else gross_pay(job, minutes)
    take_home = take_home_pay(job, gross)
    if take_home.amount <= 0:
        return None
    return ExpectedCheck(job, check_date, basis, minutes, gross, take_home)


def expected_checks(
    jobs: list[Job], shifts: list[Shift], paychecks: list[Paycheck],
    today: date, through: date,
) -> list[ExpectedCheck]:
    """Expected checks with a check date before `through`, oldest first.

    Checks you already entered are left out (yours are the real ones).
    """
    found = []
    for job in jobs:
        average = average_paid_minutes(job, shifts, today)
        n = 0
        while job.check_date(n) < through:
            check_date = job.check_date(n)
            n += 1
            if is_entered(job, check_date, paychecks):
                continue
            expected = expected_check(job, shifts, today, check_date, average)
            if expected is not None:
                found.append(expected)
    return sorted(found, key=lambda e: (e.check_date, e.job.name.casefold()))


def with_expected_paychecks(
    jobs: list[Job], shifts: list[Shift], paychecks: list[Paycheck],
    today: date, through: date,
) -> list[Paycheck]:
    """The entered paychecks plus the expected ones, as one list of Paychecks."""
    expected = expected_checks(jobs, shifts, paychecks, today, through)
    return [*paychecks, *(e.paycheck for e in expected)]
