# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Compose participant mails from blocks.

Call inside ``translation.override(registration.language)``: all texts are
translated when built. The result is rendered by ``render.py`` to text and HTML.
"""

from django.utils import formats
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from .blocks import Button, Footer, Greeting, Mail, Paragraph, Section, Ticket

_TONES = {"confirmed": "ok", "waitlisted": "info"}


def format_dates(days):
    """One time span per day, formatted like the text mails always did."""
    dates = []
    for d in days:
        start = formats.date_format(d["starts_at"], "DATETIME_FORMAT")
        end_format = "TIME_FORMAT" if d["same_day"] else "DATETIME_FORMAT"
        end = formats.date_format(d["ends_at"], end_format)
        dates.append(f"{start} – {end}")
    return dates


def ticket(context, *, status=None, tone=None):
    if tone is None:
        if context.get("unverified") or context.get("status") == "pending":
            tone = "wait"
        else:
            tone = _TONES.get(context.get("status"), "muted")
    return Ticket(
        status=status if status is not None else context["status_line"],
        tone=tone,
        title=context["title"],
        dates=format_dates(context["days"]),
        location=context.get("location", ""),
    )


def calendar_section(context, *, attached):
    links = context["calendar_links"]
    text = _(
        "One click opens the event in your calendar. The calendar file (.ics) "
        "works with Apple Calendar, Thunderbird and other programs."
    )
    if attached:
        text += " " + _("It is also attached to this mail.")
    file_button = Button(_("Calendar file"), context["calendar_file_url"])
    if len(links) == 1:
        buttons = [
            Button(_("Google Calendar"), links[0]["google"]),
            Button("Outlook", links[0]["outlook"]),
            file_button,
        ]
    else:
        text += " " + _("My registration offers each day individually.")
        buttons = [file_button]
    return Section(_("Add to your calendar"), text, buttons, icon="📅")


def my_registration_section(context, *, short=False):
    text = (
        _("There you can see your details.")
        if short
        else _(
            "There you can see your details and notes from the team, change "
            "answers or cancel your registration."
        )
    )
    if context.get("has_messages"):
        text = (
            _('The team has posted notes about this event; see "My registration".')
            + " "
            + text
        )
    return Section(
        _("My registration"),
        text,
        [Button(_("Open my registration"), context["manage_url"])],
    )


def attendance_section(context):
    due = formats.date_format(context["due_at"], "DATETIME_FORMAT")
    text = _(
        "Please confirm by %(due)s. Without confirmation, your place will be "
        "released so that someone else can take it."
    ) % {"due": due}
    return Section(
        _("Are you coming?"),
        text,
        [
            Button(_("I'm coming"), context["attend_yes_url"], primary=True, icon="✓"),
            Button(_("I can't come"), context["attend_no_url"], icon="✕"),
        ],
    )


def participant_footer(context):
    return Footer(
        [
            _("Questions? Contact us at %(contact_email)s or simply reply to this mail.")
            % {"contact_email": context["contact_email"]},
            "ticketBAR · Universität Osnabrück",
        ]
    )


def _mail(context, intro, *sections, **ticket_kw):
    blocks = [
        Greeting(_("Hello %(name)s,") % {"name": context["name"]}),
        Paragraph(intro),
        ticket(context, **ticket_kw),
        *sections,
        participant_footer(context),
    ]
    return Mail(blocks, preheader=intro)


def _verify(c):
    intro = _(
        "thank you for registering. Please confirm your email address to "
        "complete your registration."
    )
    return _mail(
        c,
        intro,
        Section(
            _("Confirm your email address"),
            _("If you do not confirm in time, your registration will lapse."),
            [Button(_("Confirm email address"), c["verify_url"], primary=True)],
        ),
    )


def _confirmed(c):
    intro = _(
        "your registration is confirmed. We look forward to seeing you! The "
        "attached calendar entry adds the event to your calendar."
    )
    sections = []
    if c.get("attend_open"):
        sections.append(attendance_section(c))
    sections.append(calendar_section(c, attached=c.get("with_ics", False)))
    sections.append(my_registration_section(c))
    return _mail(c, intro, *sections)


def _pending(c):
    intro = _(
        "we have received your registration. The team will review it and let "
        "you know."
    )
    return _mail(c, intro, my_registration_section(c))


def _waitlisted(c):
    intro = _(
        "the event is currently full, so you are on the waiting list. We will "
        "email you as soon as a seat becomes free."
    )
    return _mail(c, intro, my_registration_section(c))


def _rejected(c):
    intro = _("unfortunately we cannot offer you a seat for this event.")
    return _mail(c, intro, my_registration_section(c, short=True))


def _cancelled(c):
    intro = _("your registration has been cancelled.")
    return _mail(c, intro, my_registration_section(c, short=True))


def _event_cancelled(c):
    intro = _(
        "unfortunately the event has been cancelled. Your registration is no "
        "longer valid. The attached calendar entry removes the event from "
        "your calendar."
    )
    return _mail(c, intro, my_registration_section(c, short=True))


def _event_changed(c):
    intro = _(
        "the following has changed for the event: %(changed)s. Please note "
        "the current details below."
    ) % {"changed": ", ".join(c["changes"])}
    return _mail(c, intro, my_registration_section(c))


def _reminder(c):
    days = c["reminder_days"]
    if days > 0:
        intro = ngettext(
            "the event takes place in %(days)s day. We look forward to seeing you!",
            "the event takes place in %(days)s days. We look forward to seeing you!",
            days,
        ) % {"days": days}
    else:
        intro = _("the event takes place today. We look forward to seeing you!")
    return _mail(
        c,
        intro,
        calendar_section(c, attached=False),
        Section(
            _("Can't make it?"),
            _("Please cancel your registration so that someone else can take your place."),
            [Button(_("Open my registration"), c["manage_url"])],
        ),
    )


_BUILDERS = {
    "verify": _verify,
    "confirmed": _confirmed,
    "pending": _pending,
    "waitlisted": _waitlisted,
    "rejected": _rejected,
    "cancelled": _cancelled,
    "event_cancelled": _event_cancelled,
    "event_changed": _event_changed,
    "reminder": _reminder,
}

#: Templates ``participant_mail`` composes (the others still use .txt files).
PARTICIPANT_TEMPLATES = frozenset(_BUILDERS)


def participant_mail(template, context):
    """The mail for ``template``; raises ``KeyError`` for unknown templates."""
    return _BUILDERS[template](context)
