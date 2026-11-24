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

    vevent = icalendar.Event()
    vevent.add("uid", f"{event.uuid}@{ics_host()}")
    vevent.add("sequence", event.ics_sequence + (1 if cancelled else 0))
    vevent.add("dtstamp", timezone.now().astimezone(UTC))
    vevent.add("dtstart", event.starts_at.astimezone(UTC))
    vevent.add("dtend", event.ends_at.astimezone(UTC))
    vevent.add("summary", event.title)
    location = event.location_line()
    if location:
        vevent.add("location", location)
    vevent.add("description", description)
    vevent.add("url", url)
    if cancelled:
        vevent.add("status", "CANCELLED")
    cal.add_component(vevent)
    return cal.to_ical().decode()
