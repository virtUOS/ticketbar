# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Time arithmetic for reminders and attendance confirmation.

Pure ``datetime`` math on any object with ``starts_at``, ``attendance_enabled``,
``attendance_request_days``, ``attendance_deadline_days`` and
``promote_until_hours_before`` (no Django models imported). "n days before" is
``starts_at - n days``; the start is the first day.
"""
from datetime import timedelta


def request_time(event):
    """When the attendance request goes out, or None if the feature is off."""
    if not event.attendance_enabled:
        return None
    return event.starts_at - timedelta(days=event.attendance_request_days)


def event_deadline(event):
    """The regular confirmation deadline, or None if the feature is off."""
    if not event.attendance_enabled:
        return None
    return event.starts_at - timedelta(days=event.attendance_deadline_days)


def late_due(event, now, min_hours):
    """Deadline for a late request: the event deadline, at least ``min_hours`` from now.

    None if off or the result is not before the start (no confirmation needed)."""
    deadline = event_deadline(event)
    if deadline is None:
        return None
    due = max(deadline, now + timedelta(hours=min_hours))
    return due if due < event.starts_at else None


def reminder_time(event, days):
    return event.starts_at - timedelta(days=days)


def request_window_open(event, now):
    start = request_time(event)
    return start is not None and start <= now < event.starts_at


def deadline_after_promote_cutoff(event):
    """True if the deadline lies after promotion has already stopped."""
    hours = event.promote_until_hours_before
    return hours is not None and event.attendance_deadline_days * 24 < hours
