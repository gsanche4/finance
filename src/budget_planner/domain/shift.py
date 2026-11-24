from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from uuid import UUID, uuid4

_MINUTES_PER_DAY = 24 * 60


def minutes_between(start: time, end: time) -> int:
    """Minutes from `start` to `end`; an end at or before the start is the next day."""
    start_minute = start.hour * 60 + start.minute
    end_minute = end.hour * 60 + end.minute
    return (end_minute - start_minute) % _MINUTES_PER_DAY or _MINUTES_PER_DAY


@dataclass(eq=False)
class Shift:
    """One scheduled shift, with what actually happened if it differed.

    Being late, leaving early, staying late and a skipped or shorter meal are
    all the same thing: an actual start, end or meal. A blank actual means "as
    scheduled". A shift belongs to the pay period of its `day` (the day it
    starts), even when it ends after midnight.
    """

    job_id: UUID
    day: date
    start: time
    end: time
    meal_minutes: int = 0
    actual_start: time | None = None
    actual_end: time | None = None
    actual_meal_minutes: int | None = None
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self):
        for name in ("start", "end", "actual_start", "actual_end"):
            value = getattr(self, name)
            if value is not None:
                setattr(self, name, value.replace(second=0, microsecond=0))
        if self.start == self.end or self.worked_start == self.worked_end:
            raise ValueError("a shift cannot start and end at the same time")
        for minutes in (self.meal_minutes, self.actual_meal_minutes):
            if minutes is not None and minutes < 0:
                raise ValueError("meal minutes cannot be negative")
        if self.meal_minutes >= minutes_between(self.start, self.end) or (
            self.meal_minutes_used >= self.worked_span_minutes
        ):
            raise ValueError("the meal break must be shorter than the shift")

    # A shift is the same shift while its id is the same, even if edited.
    def __eq__(self, other):
        if not isinstance(other, Shift):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)

    @property
    def worked_start(self) -> time:
        return self.actual_start or self.start

    @property
    def worked_end(self) -> time:
        return self.actual_end or self.end

    @property
    def meal_minutes_used(self) -> int:
        if self.actual_meal_minutes is not None:
            return self.actual_meal_minutes
        return self.meal_minutes

    @property
    def worked_span_minutes(self) -> int:
        return minutes_between(self.worked_start, self.worked_end)

    @property
    def scheduled_paid_minutes(self) -> int:
        return minutes_between(self.start, self.end) - self.meal_minutes

    @property
    def paid_minutes(self) -> int:
        """Minutes that are paid: actual times if entered, minus the unpaid meal."""
        return self.worked_span_minutes - self.meal_minutes_used

    @property
    def has_actuals(self) -> bool:
        return (
            self.actual_start is not None
            or self.actual_end is not None
            or self.actual_meal_minutes is not None
        )

    @property
    def starts_at(self) -> datetime:
        return datetime.combine(self.day, self.start)

    @property
    def ends_at(self) -> datetime:
        return self.starts_at + timedelta(
            minutes=minutes_between(self.start, self.end)
        )
