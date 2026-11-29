"""Booking policy. All business time is explicit; week is the intended Saturday."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

BANGKOK = ZoneInfo("Asia/Bangkok")
PREFERRED_KICKOFF = time(13)


def local(now: datetime) -> datetime:
    if now.tzinfo is None:
        raise ValueError("timezone required")
    return now.astimezone(BANGKOK)


def week_at(now: datetime) -> date:
    here = local(now)
    sunday = here.date() - timedelta(days=(here.weekday() + 1) % 7)
    if here < datetime.combine(sunday, time(9), BANGKOK):
        sunday -= timedelta(days=7)
    return sunday + timedelta(days=6)


def deadlines(week: date):
    review = datetime.combine(week - timedelta(days=3), time(22), BANGKOK)
    return review, review + timedelta(hours=2)


def band(count: int) -> int:
    if not 0 <= count <= 21:
        raise ValueError("invalid confirmed count")
    return 3 if count >= 18 else 2 if count >= 12 else 0


@dataclass(frozen=True)
class Slot:
    field: str
    start: datetime
    minutes: int

    @property
    def end(self):
        return self.start + timedelta(minutes=self.minutes)


def eligible_kickoff(slot: Slot, week: date, now: datetime, lead: int) -> bool:
    day = local(slot.start).date()
    return (
        day in (week, week + timedelta(days=1))
        and slot.start >= datetime.combine(day, time(12), BANGKOK)
        and slot.end <= datetime.combine(day, time(18), BANGKOK)
        and slot.start > now
        and slot.start >= now + timedelta(minutes=lead)
    )


class Action(StrEnum):
    WAIT = "WAIT"
    KEEP = "KEEP"
    SEARCH = "SEARCH"
    BOOK = "BOOK"
    EXTEND = "EXTEND"
    CHANGE_SLOT = "CHANGE_SLOT"
    REDUCE = "REDUCE"
    CANCEL = "CANCEL"
    SELECT_SLOT = "SELECT_SLOT"
    REVIEW = "REVIEW_REQUIRED"
    NONE = "NO_ACTION"


@dataclass(frozen=True)
class Decision:
    action: Action
    reason: str
    target: int = 0
    slots: tuple[Slot, ...] = ()


def ranked(
    windows, week, now, target, increment, target_time=PREFERRED_KICKOFF, lead=0
) -> tuple[Slot, ...]:
    if increment <= 0 or lead < 0:
        raise ValueError("invalid booking policy")
    minimum = 60 if target == 90 else 90
    options = {}
    for w in windows:
        day = local(w.start).date()
        if day not in (week, week + timedelta(days=1)):
            continue
        start = max(w.start, datetime.combine(day, time(12), BANGKOK))
        end = min(w.end, datetime.combine(day, time(18), BANGKOK))
        while start < end:
            available = int((end - start).total_seconds() // 60)
            length = min(target, available) // increment * increment
            slot = Slot(w.field, start, length)
            if length >= minimum and eligible_kickoff(slot, week, now, lead):
                proximity = abs(
                    (start - datetime.combine(day, target_time, BANGKOK)).total_seconds()
                )
                options[slot] = (-length, day != week, proximity)
            start += timedelta(minutes=15)
    best = min(options.values(), default=None)
    return tuple(
        sorted((s for s in options if options[s] == best), key=lambda s: (s.start, s.field))
    )


def decide(
    *,
    week: date,
    now: datetime,
    count: int,
    booking: Slot | None,
    status: str,
    windows: tuple[Slot, ...] | None = None,
    critical=False,
    keep=False,
    increment=30,
    target_time=PREFERRED_KICKOFF,
    lead=0,
) -> Decision:
    here = local(now)
    review, cutoff = deadlines(week)
    teams = band(count)
    if status in ("COMPLETED", "CANCELLED", "IN_PROGRESS"):
        return Decision(Action.NONE, "inactive")
    if booking and critical and now >= review:
        return (
            Decision(Action.CANCEL, "wednesday_cancel")
            if now < cutoff
            else Decision(Action.REVIEW, "missed_cutoff")
        )
    if booking and booking.start <= now:
        return Decision(Action.NONE, "kickoff")
    if not booking and here >= datetime.combine(week + timedelta(days=1), time(18), BANGKOK):
        return Decision(Action.NONE, "week_finished")
    if not booking and now < review:
        teams = 3
    if not teams:
        return Decision(
            Action.REVIEW if booking and now >= review else Action.WAIT, "insufficient_count"
        )
    target = 150 if teams == 3 else 90
    if booking and booking.minutes == target:
        return Decision(Action.KEEP, "aligned", target)
    if booking and keep:
        return Decision(Action.KEEP, "admin_keep", target)
    if booking and booking.minutes > target:
        if now < review:
            return Decision(Action.WAIT, "await_review", target)
        return Decision(
            Action.REVIEW, "reduce_or_keep", target, (Slot(booking.field, booking.start, target),)
        )
    if windows is None:
        return Decision(Action.SEARCH, "seek_extension" if booking else "seek_booking", target)
    if booking:
        for w in windows:
            if w.field == booking.field and w.start <= booking.end < w.end:
                available = min(target, int((w.end - booking.start).total_seconds() // 60))
                minutes = available // increment * increment
                extension = Slot(booking.field, booking.start, minutes)
                if minutes > booking.minutes and eligible_kickoff(extension, week, now, lead):
                    return Decision(
                        Action.EXTEND,
                        "extend_first",
                        target,
                        (extension,),
                    )
        windows = tuple(w for w in windows if w.minutes > booking.minutes)
    slots = ranked(windows, week, here, target, increment, target_time, lead)
    if booking:
        slots = tuple(s for s in slots if s.minutes > booking.minutes)
    if not slots:
        return Decision(Action.WAIT, "no_improvement" if booking else "no_slot", target)
    first = next(iter(slots))
    if len(slots) > 1:
        return Decision(Action.SELECT_SLOT, "equal_candidates", target, slots)
    if booking:
        if local(first.start).date() != local(booking.start).date():
            return Decision(Action.REVIEW, "cross_day", target, slots)
        return Decision(Action.CHANGE_SLOT, "better_slot", target, slots)
    if here.date() >= week or (now >= review and teams == 2):
        return Decision(Action.REVIEW, "approval_required", target, slots)
    return Decision(Action.BOOK, "suitable_slot", target, slots)
