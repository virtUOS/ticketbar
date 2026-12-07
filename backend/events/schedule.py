# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Days of an event: rules, derived bounds and ``set_days``."""
from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from typing import TypedDict

from django.conf import settings
from django.db.models import F
from django.utils import timezone

from events.models import Event, EventDay
from program.models import Item
from program.placement import unplace

DayInput = TypedDict(
    "DayInput", {"date": date, "start_time": time, "duration_minutes": int}
)

STEP_MINUTES = 15
MAX_DURATION_MINUTES = 720
MAX_DAYS = 14
MIN_DATE = date(2000, 1, 1)
MAX_DATE = date(2100, 12, 31)


class ScheduleError(Exception):
    def __init__(self, codes):
        super().__init__(",".join(codes))
        self.codes = list(codes)


def limits():
    return {
        "start_hour_min": settings.TICKETBAR_START_HOUR_MIN,
        "start_hour_max": settings.TICKETBAR_START_HOUR_MAX,
        "step_minutes": STEP_MINUTES,
        "max_duration_minutes": MAX_DURATION_MINUTES,
        "max_days": MAX_DAYS,
    }


def validate_days(days):
    """Return the error codes (empty = valid), each at most once."""
    lim = limits()
    codes = []

    def add(code):
        if code not in codes:
            codes.append(code)

    if not days:
        add("required")
    if len(days) > lim["max_days"]:
        add("too_many")
    dates = [d["date"] for d in days]
    if any(not MIN_DATE <= d <= MAX_DATE for d in dates):
        add("date_range")
    if len(set(dates)) != len(dates):
        add("duplicate_date")
    if any(
        d["start_time"].minute % STEP_MINUTES
        or d["start_time"].second
        or d["start_time"].microsecond
        for d in days
    ):
        add("start_grid")
    for d in days:
        minutes = d["start_time"].hour * 60 + d["start_time"].minute
        if (
            minutes < lim["start_hour_min"] * 60
            or minutes > lim["start_hour_max"] * 60
        ):
            add("start_hours")
            break
    if any(d["duration_minutes"] % STEP_MINUTES for d in days):
        add("duration_grid")
    if any(
        not 0 < d["duration_minutes"] <= lim["max_duration_minutes"] for d in days
    ):
        add("duration_range")
    return codes


def day_bounds(day):
    start = timezone.make_aware(
        datetime.combine(day["date"], day["start_time"].replace(tzinfo=None)),
        timezone.get_default_timezone(),
    )
    # Add the duration in UTC: it is elapsed time, not wall-clock time.
    end = (
        start.astimezone(dt_timezone.utc) + timedelta(minutes=day["duration_minutes"])
    ).astimezone(timezone.get_default_timezone())
    return start, end


def event_day_bounds(event):
    """(start, end) of each of the event's days in date order (uses a
    prefetched ``days``); an event without days counts as one day, unless
    its date is still open (then there are none)."""
    days = [
        day_bounds(
            {
                "date": d.date,
                "start_time": d.start_time,
                "duration_minutes": d.duration_minutes,
            }
        )
        for d in event.days.all()
    ]
    if not days and event.starts_at is None:
        return []
    if len(days) <= 1:
        # Legacy single-day events: starts_at/ends_at are exact (seconds).
        return [(event.starts_at, event.ends_at)]
    return days


def event_bounds(days):
    bounds = [day_bounds(d) for d in days]
    return min(b[0] for b in bounds), max(b[1] for b in bounds)


def _as_tuples(days):
    return sorted(
        (d["date"], d["start_time"].replace(second=0, microsecond=0), d["duration_minutes"])
        for d in days
    )


def set_days(event, days):
    """Replace the event's days and derive ``starts_at``/``ends_at``.

    Call inside an open transaction with the event row locked. Returns True if
    the days changed."""
    old = [(d.date, d.start_time, d.duration_minutes) for d in event.days.all()]
    if old == _as_tuples(days):
        return False  # unchanged (legacy days stay valid): not a change
    codes = validate_days(days)
    if codes:
        raise ScheduleError(codes)
    new = _as_tuples(days)
    event.days.all().delete()
    EventDay.objects.bulk_create(
        EventDay(
            event=event,
            date=d,
            start_time=t,
            duration_minutes=m,
        )
        for d, t, m in new
    )
    unplace(
        Item.objects.filter(event=event, date__isnull=False).exclude(
            date__in=[d for d, _t, _m in new]
        ),
        published=event.program_published,
        now=timezone.now(),
    )
    starts_at, ends_at = event_bounds(days)
    bounds_changed = (event.starts_at, event.ends_at) != (starts_at, ends_at)
    event.starts_at, event.ends_at = starts_at, ends_at
    event.ics_day_count = max(event.ics_day_count, len(old), len(new))
    event.save()  # bumps ics_sequence itself when the bounds changed
    if not bounds_changed:
        Event.objects.filter(pk=event.pk).update(ics_sequence=F("ics_sequence") + 1)
        event.refresh_from_db(fields=["ics_sequence"])
    return True
