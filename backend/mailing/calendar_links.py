# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Deep links that add an event day to Google or Outlook calendar.

Only plain links: nothing is requested before the participant clicks.
Times are UTC; the description is the participant's "My registration" page.
"""
from datetime import UTC
from urllib.parse import quote, urlencode

from events.schedule import event_day_bounds
from mailing.links import manage_url
from registrations.engine.status import CONFIRMED

GOOGLE_URL = "https://calendar.google.com/calendar/render"
OUTLOOK_URL = "https://outlook.office.com/calendar/0/deeplink/compose"


def _utc(value):
    return value.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _quote_keep_slash(value, safe, encoding, errors):
    return quote(value, safe="/", encoding=encoding, errors=errors)


def _query(params, *, keep_slash=False):
    return urlencode(params, quote_via=_quote_keep_slash if keep_slash else quote)


def _online_url(registration):
    """The event's online link, only for confirmed registrations with verified
    mail (same rule as the "My registration" API)."""
    event = registration.event
    unverified = event.require_email_verification and registration.email_verified_at is None
    if registration.status == CONFIRMED and not unverified:
        return event.online_url
    return ""


def links_for(registration):
    """One entry per event day: ``{"day": n | None, "google": url, "outlook": url}``.

    ``day`` is 1-based and None for a single-day event.
    """
    event = registration.event
    bounds = event_day_bounds(event)
    description = manage_url(registration)
    location = event.location_line()
    online_url = _online_url(registration)
    if online_url:
        if location:
            description = f"{description}\n{online_url}"
        else:
            location = online_url
    links = []
    for n, (start, end) in enumerate(bounds, start=1):
        google = {
            "action": "TEMPLATE",
            "text": event.title,
            "dates": f"{_utc(start)}/{_utc(end)}",
            "details": description,
        }
        outlook = {
            "path": "/calendar/action/compose",
            "rru": "addevent",
            "subject": event.title,
            "startdt": _utc(start),
            "enddt": _utc(end),
            "body": description,
        }
        if location:
            google["location"] = location
            outlook["location"] = location
        links.append(
            {
                "day": n if len(bounds) > 1 else None,
                "google": f"{GOOGLE_URL}?{_query(google, keep_slash=True)}",
                "outlook": f"{OUTLOOK_URL}?{_query(outlook)}",
            }
        )
    return links
