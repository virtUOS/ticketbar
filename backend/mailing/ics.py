# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Calendar entry (iCalendar, METHOD:PUBLISH) for a registration's event.

Texts depend on the active language (venue line, link label); callers build
the ICS inside ``translation.override(registration.language)``.
"""
from datetime import UTC
from urllib.parse import urlsplit

import icalendar
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext as _

from events.schedule import event_day_bounds
from mailing.links import manage_url

ICS_FILENAME = "event.ics"
ICS_MIMETYPE = "text/calendar; method=PUBLISH; charset=UTF-8"


def ics_host():
    return urlsplit(settings.TICKETBAR_PUBLIC_BASE_URL).hostname or "localhost"


def build_ics(registration, *, cancelled=False):
    """Return the ICS text for ``registration``'s event.

    With ``cancelled=True`` the entry carries ``STATUS:CANCELLED`` and a
    sequence one above the event's, so calendars drop it. The bump is computed,
    not stored: all registrations of the event share ``ics_sequence``.
    """
    event = registration.event
    url = manage_url(registration)
    description = "\n\n".join(
        part for part in (event.summary, f"{_('My registration')}: {url}") if part
    )

    cal = icalendar.Calendar()
    cal.add("prodid", "-//ticketBAR//ticketbar//EN")
    cal.add("version", "2.0")
    cal.add("method", "PUBLISH")

    host = ics_host()
    bounds = event_day_bounds(event)
    location = event.location_line()
    # Days that were removed later keep their UID in the calendars of everyone
    # who got an earlier ICS: cancel them (up to the high-water mark).
    slots = [(n, b, cancelled) for n, b in enumerate(bounds, start=1)]
    slots += [
        (n, bounds[-1], True)
        for n in range(len(bounds) + 1, event.ics_day_count + 1)
    ]
    for n, (start, end), is_cancelled in slots:
        vevent = icalendar.Event()
        # The first day always keeps the plain UID, so an entry created while
        # the event had one day is updated, not duplicated, when days are added.
        suffix = f"-{n}" if n > 1 else ""
        vevent.add("uid", f"{event.uuid}{suffix}@{host}")
        vevent.add("sequence", event.ics_sequence + (1 if is_cancelled else 0))
        vevent.add("dtstamp", timezone.now().astimezone(UTC))
        vevent.add("dtstart", start.astimezone(UTC))
        vevent.add("dtend", end.astimezone(UTC))
        vevent.add("summary", event.title)
        if location:
            vevent.add("location", location)
        vevent.add("description", description)
        vevent.add("url", url)
        if is_cancelled:
            vevent.add("status", "CANCELLED")
        cal.add_component(vevent)
    return cal.to_ical().decode()
