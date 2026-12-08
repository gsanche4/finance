"""What the Income schedule calendar shows (no Flask in here)."""

import calendar
from dataclasses import dataclass
from datetime import date

from dateutil.relativedelta import relativedelta

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.projection import ExpectedCheck, expected_check
from budget_planner.domain.shift import Shift
from budget_planner.domain.wages import PeriodPay, gross_pay, period_pay

WEEKDAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")


@dataclass(frozen=True)
class CalendarDay:
    day: date
    in_month: bool
    is_today: bool
    is_selected: bool
    in_period: bool          # inside the pay period of the selected day
    shifts: tuple[Shift, ...]


@dataclass(frozen=True)
class ShiftRow:
    """A shift of the selected day, and how what happened differs from the schedule."""

    shift: Shift
    job_name: str
    difference_minutes: int          # paid minutes minus scheduled; 0 when as scheduled
    difference: Money                # the same, in dollars before tax
    counted: bool = True             # False after the job's last day

    @property
    def difference_abs(self) -> Money:
        return Money(abs(self.difference.amount))


@dataclass(frozen=True)
class JobPeriod:
    """One job's pay period around the selected day.

    `pay` is None before its first period, and for a period that starts after
    the job's last day (`ended`).
    """

    job: Job
    pay: PeriodPay | None
    estimate: ExpectedCheck | None = None    # when the period has no shifts yet: what the average says
    ended: bool = False


@dataclass(frozen=True)
class ScheduleView:
    month: date                       # the 1st of the month shown
    previous_month: date
    next_month: date
    today: date
    selected: date
    weeks: list[list[CalendarDay]]
    day_shifts: list[ShiftRow]        # the selected day's shifts
    periods: list[JobPeriod]
    jobs: list[Job]
    job_names: dict                   # job id -> name
    default_meal_minutes: int

    @property
    def several_jobs(self) -> bool:
        return len(self.jobs) > 1


def parse_month(text: str) -> date | None:
    """"2026-11" -> the 1st of that month; None for anything else."""
    try:
        year, month = text.split("-")
        return date(int(year), int(month), 1)
    except ValueError:
        return None


def parse_day(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def schedule_view(
    jobs: list[Job], shifts: list[Shift], today: date,
    month_text: str = "", day_text: str = "",
) -> ScheduleView:
    """The month grid and the selected day's details.

    A `day` picks the month and the selected day. Otherwise a `month` is shown
    with today selected if it is in that month, else its 1st. With neither,
    this month and today.

    Only hourly jobs belong here: a salary needs no shifts. The shaded days are
    the selected day's pay period of the first job (A to Z) that has one.
    """
    jobs = sorted((j for j in jobs if not j.is_salaried), key=lambda job: job.name.casefold())
    hourly = {job.id for job in jobs}
    shifts = [shift for shift in shifts if shift.job_id in hourly]
    day = parse_day(day_text)
    month = parse_month(month_text)
    if day is not None:
        month, selected = day.replace(day=1), day
    elif month is not None:
        selected = today if today.replace(day=1) == month else month
    else:
        month, selected = today.replace(day=1), today

    by_day: dict[date, list[Shift]] = {}
    for shift in shifts:
        by_day.setdefault(shift.day, []).append(shift)
    for same_day in by_day.values():
        same_day.sort(key=lambda shift: shift.start)

    periods = []
    for job in jobs:
        check = job.check_date_for(selected)
        pay = period_pay(job, shifts, check) if check else None
        if pay is not None and not job.employed_days(pay.date_range):
            periods.append(JobPeriod(job, None, None, ended=True))
            continue
        estimate = None
        if pay is not None and not pay.shifts:
            estimate = expected_check(job, shifts, today, check)
        periods.append(JobPeriod(job, pay, estimate))
    shaded = next((p.pay.date_range for p in periods if p.pay), None)

    weeks = []
    days = list(calendar.Calendar(firstweekday=6).itermonthdates(month.year, month.month))
    for start in range(0, len(days), 7):
        weeks.append([
            CalendarDay(
                day=each, in_month=each.month == month.month, is_today=each == today,
                is_selected=each == selected,
                in_period=shaded is not None and shaded.contains(each),
                shifts=tuple(by_day.get(each, ())),
            )
            for each in days[start:start + 7]
        ])

    return ScheduleView(
        month=month,
        previous_month=month - relativedelta(months=1),
        next_month=month + relativedelta(months=1),
        today=today, selected=selected, weeks=weeks,
        day_shifts=[_shift_row(shift, jobs) for shift in by_day.get(selected, ())],
        periods=periods, jobs=jobs,
        job_names={job.id: job.name for job in jobs},
        default_meal_minutes=jobs[0].unpaid_meal_minutes if jobs else 0,
    )


def _shift_row(shift: Shift, jobs: list[Job]) -> ShiftRow:
    job = next((job for job in jobs if job.id == shift.job_id), None)
    minutes = shift.paid_minutes - shift.scheduled_paid_minutes
    return ShiftRow(
        shift=shift,
        job_name=job.name if job else "?",
        difference_minutes=minutes,
        difference=gross_pay(job, minutes) if job else Money.zero(),
        counted=job.works_on(shift.day) if job else True,
    )
