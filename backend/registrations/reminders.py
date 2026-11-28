# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Reminder timeline entries ("n days before the start") for the background run."""
from datetime import UTC, datetime

from django.db import transaction
from django.utils import timezone

from events.models import Event
from registrations import services
from registrations.attendance import reminder_time
from registrations.engine.status import CONFIRMED
from registrations.models import Registration, TimelineEntry

_MIN = datetime.min.replace(tzinfo=UTC)


def due_reminder(registration, event, now):
    """The reminder day ``d`` to send now, or None.

    Candidate: the smallest ``d`` with ``reminder_time(d) <= now < starts_at``.
    Skipped if already sent, if the registration was confirmed (or its mail
    verified) after the reminder time, or if the attendance confirmation was
    still open at the reminder time (requested, with a deadline). The caller holds the event lock.
    """
    if not now < event.starts_at:
        return None
    due = [d for d in event.reminder_days if reminder_time(event, d) <= now]
    if not due:
        return None
    days = min(due)
    at = reminder_time(event, days)
    if TimelineEntry.objects.filter(
        registration=registration, kind=TimelineEntry.Kind.REMINDER, data__days=days
    ).exists():
        return None
    since = max(registration.status_changed_at, registration.email_verified_at or _MIN)
    if since > at:
        return None
    requested = registration.attendance_requested_at
    confirmed = registration.attendance_confirmed_at
    if (
        requested is not None
        and registration.attendance_due_at is not None
        and requested <= at
        and (confirmed is None or confirmed > at)
    ):
        return None
    return days


def send_reminders(now=None, limit=500):
    """Write one REMINDER entry per due registration. Returns their number."""
    now = now or timezone.now()
    events = Event.objects.filter(
        status=Event.Status.PUBLISHED, starts_at__gt=now
    ).exclude(reminder_days=[])
    event_ids = [
        e.pk
        for e in events.order_by("pk")
        if e.reminder_days
        and min(reminder_time(e, d) for d in e.reminder_days) <= now
    ]
    count = 0
    for event_id in event_ids:
        if count >= limit:
            break
        with transaction.atomic():
            event = services.lock_event(event_id)
            if event.status != Event.Status.PUBLISHED or not event.reminder_days:
                continue
            candidates = (
                Registration.objects.select_for_update()
                .filter(event=event, status=CONFIRMED)
                .filter(services._mail_ok(event))
                .order_by("id")
            )
            for registration in candidates:
                if count >= limit:
                    break
                days = due_reminder(registration, event, now)
                if days is None:
                    continue
                services._add_timeline(
                    registration, TimelineEntry.Kind.REMINDER, {"days": days}, now
                )
                count += 1
    return count
