# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Send one sample mail of every kind (for viewing in Mailpit). Development only.

Fixed fake data, composed and rendered like the real mails but sent directly:
no ``SentMail`` row and no database objects.
"""

from datetime import datetime, timedelta
from urllib.parse import quote

import icalendar
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import formats, timezone, translation
from django.utils.translation import gettext as _

from mailing import calendar_links
from mailing.compose import (
    invite_code_mail,
    organizer_invitation_mail,
    participant_mail,
    team_invitation_mail,
)
from mailing.ics import ICS_FILENAME, ICS_MIMETYPE
from mailing.invitations import _organizer_role_label
from mailing.notify import _subject, status_label
from mailing.render import render_both
from mailing.send import build_message

TITLE = "Workshop: Prototyping mit KI"
CONTACT = "hoi@example.org"
LOCATION = "House of Innovation, Raum 1.12, Osnabrück"
TOKEN = "muster-token-0123456789"


def _url(path=""):
    return f"{settings.TICKETBAR_PUBLIC_BASE_URL}{path}"


def _day(offset):
    """10:00-16:00 local time, ``offset`` days after the fixed first day."""
    start = timezone.make_aware(datetime(2027, 3, 18, 10, 0)) + timedelta(days=offset)
    return start, start + timedelta(hours=6)


def _days(count):
    days = []
    for n in range(count):
        start, end = _day(n)
        days.append({"starts_at": start, "ends_at": end, "same_day": True})
    return days


def _calendar_links(days):
    links = []
    for n in range(1, len(days) + 1):
        text = quote(TITLE)
        links.append(
            {
                "day": n if len(days) > 1 else None,
                "google": f"{calendar_links.GOOGLE_URL}?action=TEMPLATE&text={text}",
                "outlook": f"{calendar_links.OUTLOOK_URL}?subject={text}",
            }
        )
    return links


def _participant_context(days):
    manage = _url(f"/r/{TOKEN}")
    due = timezone.make_aware(datetime(2027, 3, 11, 12, 0))
    return {
        "name": "Dr. Alex Muster",
        "status_line": status_label("confirmed"),
        "title": TITLE,
        "starts_at": days[0]["starts_at"],
        "ends_at": days[-1]["ends_at"],
        "same_day": len(days) == 1,
        "days": days,
        "location": LOCATION,
        "manage_url": manage,
        "verify_url": f"{manage}?verify=1",
        "contact_email": CONTACT,
        "changes": [_("time"), _("place")],
        "status": "confirmed",
        "unverified": False,
        "with_ics": True,
        "calendar_links": _calendar_links(days),
        "calendar_file_url": _url(f"/api/public/registrations/{TOKEN}/calendar.ics"),
        "due_at": due,
        "attend_open": True,
        "attend_yes_url": f"{manage}?attend=1",
        "attend_no_url": f"{manage}?attend=0",
        "reminder_days": 3,
        "question_label": "Welches Menü möchten Sie?",
        "question_hint": "Bitte wählen Sie eine Option.",
        "answer_links": [
            ("Vegetarisch", f"{manage}?q=1&a=0"),
            ("Vegan", f"{manage}?q=1&a=1"),
            ("Mit Fleisch", f"{manage}?q=1&a=2"),
        ],
        "contribution_title": "Prototyping mit KI in der Lehre",
        "contribution_note": (
            "Vielen Dank für den spannenden Vorschlag.\n"
            "Details: https://example.org/programm"
        ),
        "contribution_when": "6. Oktober 2027, 09:30\u201310:15",
        "contribution_room": "Saal A",
        "has_messages": True,
        "has_participant_pages": True,
        "message_body": (
            "Bitte bringen Sie einen eigenen Laptop mit.\n"
            "Der Raum öffnet um 9:30 Uhr. Details: https://example.org/anfahrt"
        ),
    }


def _sample_ics(days):
    """A calendar file from the fake data (no DB), like the real attachment."""
    cal = icalendar.Calendar()
    cal.add("prodid", "-//ticketBAR//ticketbar//EN")
    cal.add("version", "2.0")
    cal.add("method", "PUBLISH")
    for n, day in enumerate(days, start=1):
        vevent = icalendar.Event()
        vevent.add("uid", f"muster-{n}@example.org")
        vevent.add("dtstamp", day["starts_at"])
        vevent.add("dtstart", day["starts_at"])
        vevent.add("dtend", day["ends_at"])
        vevent.add("summary", TITLE)
        vevent.add("location", LOCATION)
        cal.add_component(vevent)
    return {
        "filename": ICS_FILENAME,
        "content": cal.to_ical().decode(),
        "mimetype": ICS_MIMETYPE,
    }


def _status_context(template, base):
    """Per-template tweaks so status line and tone match the mail."""
    context = dict(base)
    status = {
        "verify": "pending",
        "pending": "pending",
        "waitlisted": "waitlisted",
        "rejected": "rejected",
        "cancelled": "cancelled",
        "event_cancelled": "cancelled",
        "attendance_released": "cancelled",
    }.get(template, "confirmed")
    context["status"] = status
    context["unverified"] = template == "verify"
    context["with_ics"] = template in ("confirmed", "event_changed", "event_cancelled")
    context["status_line"] = status_label(
        status,
        unverified=context["unverified"],
        position=2 if status == "waitlisted" else None,
    )
    return context


PARTICIPANT_ORDER = [
    "verify",
    "confirmed",
    "pending",
    "waitlisted",
    "rejected",
    "cancelled",
    "event_cancelled",
    "event_changed",
    "reminder",
    "attendance_request",
    "attendance_nudge",
    "attendance_released",
    "message",
    "inquiry",
    "contribution_submitted",
    "contribution_accepted",
    "contribution_rejected",
    "contribution_scheduled",
]


def _samples():
    """(subject, mail, attachments): 18 participant mails, 3 invitations, multi-day confirmed."""
    day = _days(1)
    base = _participant_context(day)
    samples = []
    for template in PARTICIPANT_ORDER:
        context = _status_context(template, base)
        if template == "message":
            subject = f"{TITLE}: Hinweise zur Anreise"
        else:
            subject = _subject(template, TITLE)
        attachments = [_sample_ics(day)] if context["with_ics"] else []
        samples.append((subject, participant_mail(template, context), attachments))

    expires_at = timezone.make_aware(datetime(2027, 3, 31, 23, 59))
    expires = formats.date_format(expires_at, "DATE_FORMAT")
    team = {
        "title": TITLE,
        "organizer": "House of Innovation",
        "inviter": "Jordan Beispiel",
        "url": _url("/invitations/muster-einladung"),
        "expires": expires,
    }
    samples.append(
        (_("Team invitation: %(title)s") % {"title": TITLE}, team_invitation_mail(team), [])
    )
    organizer = {
        "organizer": "House of Innovation",
        "inviter": "Jordan Beispiel",
        "role": _organizer_role_label("member"),
        "url": _url("/invitations/muster-einladung"),
        "expires": expires,
    }
    samples.append(
        (
            _("Invitation: %(organizer)s in ticketBAR")
            % {"organizer": organizer["organizer"]},
            organizer_invitation_mail(organizer),
            [],
        )
    )
    code = {
        "title": TITLE,
        "starts_at": day[0]["starts_at"],
        "days": day,
        "location": LOCATION,
        "code": "MUSTER-4711",
        "url": _url("/e/workshop-prototyping?code=MUSTER-4711"),
        "expires": formats.date_format(expires_at, "DATETIME_FORMAT"),
    }
    samples.append(
        (_("Your invitation: %(title)s") % {"title": TITLE}, invite_code_mail(code), [])
    )

    multi = _status_context("confirmed", _participant_context(_days(3)))
    samples.append(
        (
            _subject("confirmed", TITLE),
            participant_mail("confirmed", multi),
            [_sample_ics(_days(3))],
        )
    )
    return samples


class Command(BaseCommand):
    help = "Send one sample mail of every kind (development only, DEBUG=True)."

    def add_arguments(self, parser):
        parser.add_argument("--to", default="sample@example.org", help="Recipient address")
        parser.add_argument("--lang", default="de", choices=["de", "en"])

    def handle(self, *args, to, lang, **options):
        if not settings.DEBUG:
            raise CommandError("mail_samples only runs with DEBUG=True.")
        count = 0
        with translation.override(lang):
            for subject, mail, attachments in _samples():
                text, html = render_both(mail)
                build_message(
                    to=to,
                    subject=f"[Muster] {subject}",
                    text=text,
                    html=html,
                    reply_to=CONTACT,
                    attachments=attachments,
                ).send()
                count += 1
        self.stdout.write(f"{count} sample mails sent to {to}.")
