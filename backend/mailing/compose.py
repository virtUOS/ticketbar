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
    """The calendar section, or None if there is no calendar link at all."""
    links = context["calendar_links"]
    if not links:
        return None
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
            Button(_("Outlook"), links[0]["outlook"]),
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
    if context.get("has_participant_pages"):
        text = (
            _(
                "Further information for participants (for example hotels) is "
                'available under "My registration".'
            )
            + " "
            + text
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


def attendance_section(context, *, explain=True):
    """"Are you coming?"; ``explain=False``: buttons only (the intro names the deadline)."""
    text = ""
    if explain:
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


def _brand_footer(first_line):
    return Footer([first_line, "ticketBAR · Universität Osnabrück"])


def _invitation_mail(intro, context):
    """Shared shape of team and organizer invitations (no card, no participant)."""
    text = (
        _("Open the link and log in to accept the invitation.")
        + " "
        + _("The invitation is valid until %(expires)s.") % {"expires": context["expires"]}
    )
    return Mail(
        [
            Greeting(_("Hello,")),
            Paragraph(intro),
            Section(
                _("Accept invitation"),
                text,
                [Button(_("Accept invitation"), context["url"], primary=True)],
            ),
            _brand_footer(
                _("Questions? Simply reply to this mail to reach %(inviter)s.")
                % {"inviter": context["inviter"]}
            ),
        ],
        preheader=intro,
    )


def team_invitation_mail(context):
    intro = _(
        "%(inviter)s invites you to join the team of the event \"%(title)s\" "
        "(%(organizer)s). As a team member you can manage the event and its "
        "registrations in ticketBAR."
    ) % {
        "inviter": context["inviter"],
        "title": context["title"],
        "organizer": context["organizer"],
    }
    return _invitation_mail(intro, context)


def organizer_invitation_mail(context):
    intro = _(
        "%(inviter)s invites you to join \"%(organizer)s\" in ticketBAR with the "
        "level \"%(role)s\". As a member you can create events for %(organizer)s in "
        "ticketBAR."
    ) % {
        "inviter": context["inviter"],
        "organizer": context["organizer"],
        "role": context["role"],
    }
    return _invitation_mail(intro, context)


def invite_code_mail(context):
    intro = _('you are invited to the event "%(title)s".') % {"title": context["title"]}
    section = Section(
        _("Register now"),
        _("The code is valid until %(expires)s.") % {"expires": context["expires"]}
        if context["expires"]
        else "",
        [Button(_("Register"), context["url"], primary=True)],
    )
    return Mail(
        [
            Greeting(_("Hello,")),
            Paragraph(intro),
            Ticket(
                status=_("Invitation"),
                tone="info",
                title=context["title"],
                dates=format_dates(context["days"]),
                location=context.get("location", ""),
                code=context["code"],
            ),
            section,
            _brand_footer(_("Questions? Simply reply to this mail.")),
        ],
        preheader=intro,
    )


def _mail(
    context, intro, *sections, with_ticket=True, preheader=None, **ticket_kw
):
    """Greeting, optional intro and ticket card, then the sections (None is skipped)."""
    blocks = [Greeting(_("Hello %(name)s,") % {"name": context["name"]})]
    if intro:
        blocks.append(Paragraph(intro))
    if with_ticket:
        blocks.append(ticket(context, **ticket_kw))
    blocks.extend(s for s in sections if s is not None)
    blocks.append(participant_footer(context))
    return Mail(blocks, preheader=intro if preheader is None else preheader)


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


def _due(c):
    return (
        formats.date_format(c["due_at"], "DATETIME_FORMAT") if c.get("due_at") else ""
    )


def _attendance_request(c):
    intro = _(
        "please confirm by %(due)s that you will attend. Otherwise your place "
        "will be released so that someone else can take it."
    ) % {"due": _due(c)}
    return _mail(
        c,
        intro,
        attendance_section(c, explain=False),
        calendar_section(c, attached=False),
        my_registration_section(c),
    )


def _attendance_nudge(c):
    intro = _(
        "are you still coming? Please confirm your attendance by %(due)s, "
        "otherwise your place will be released."
    ) % {"due": _due(c)}
    return _mail(
        c, intro, attendance_section(c, explain=False), my_registration_section(c)
    )


def _attendance_released(c):
    intro = _(
        "Your place was released because no confirmation arrived by %(due)s."
    ) % {"due": _due(c)}
    return _mail(c, intro, my_registration_section(c, short=True))


def _first_line(text, limit=120):
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line if len(line) <= limit else line[: limit - 1] + "…"
    return ""


def _message(c):
    return _mail(
        c,
        "",
        Section(
            _("Message from the team"), c["message_body"], icon="✉", team_text=True
        ),
        Paragraph(
            _('This message comes from the team of the event "%(title)s".')
            % {"title": c["title"]}
        ),
        my_registration_section(c),
        preheader=_first_line(c["message_body"]),
    )


def _inquiry(c):
    intro = _('The team of "%(title)s" has a question for you:') % {"title": c["title"]}
    return _mail(
        c,
        intro,
        Section(
            c["question_label"],
            c["question_hint"],
            [Button(label, url) for label, url in c["answer_links"]],
            team_text=True,
        ),
        Paragraph(
            _(
                'One click opens your registration with this answer selected. '
                'It is only saved when you press "Submit".'
            )
        ),
        my_registration_section(c),
        with_ticket=False,
    )


def _contribution_note(c):
    note = (c.get("contribution_note") or "").strip()
    if not note:
        return None
    return Section(_("Note from the team"), note, icon="✉", team_text=True)


def _contribution_submitted(c):
    intro = _(
        'thank you for your contribution "%(title)s". We will get back to you '
        'as soon as a decision has been made. Until then you can edit or '
        'withdraw it under "My registration".'
    ) % {"title": c["contribution_title"]}
    return _mail(c, intro, my_registration_section(c, short=True), with_ticket=False)


def _contribution_accepted(c):
    intro = _(
        'we are delighted: your contribution "%(title)s" has been accepted. '
        "You will learn time and room as soon as the programme is set."
    ) % {"title": c["contribution_title"]}
    return _mail(
        c,
        intro,
        _contribution_note(c),
        my_registration_section(c, short=True),
        with_ticket=False,
    )


def _contribution_rejected(c):
    intro = _(
        'unfortunately we could not accept your contribution "%(title)s".'
    ) % {"title": c["contribution_title"]}
    return _mail(
        c,
        intro,
        _contribution_note(c),
        my_registration_section(c, short=True),
        with_ticket=False,
    )


def _contribution_scheduled(c):
    room = c.get("contribution_room") or ""
    when = c["contribution_when"]
    if room:
        intro = _(
            'your contribution "%(title)s" is scheduled for %(when)s, %(room)s.'
        ) % {"title": c["contribution_title"], "when": when, "room": room}
    else:
        intro = _('your contribution "%(title)s" is scheduled for %(when)s.') % {
            "title": c["contribution_title"],
            "when": when,
        }
    return _mail(c, intro, my_registration_section(c, short=True), with_ticket=False)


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
    "attendance_request": _attendance_request,
    "attendance_nudge": _attendance_nudge,
    "attendance_released": _attendance_released,
    "message": _message,
    "inquiry": _inquiry,
    "contribution_submitted": _contribution_submitted,
    "contribution_accepted": _contribution_accepted,
    "contribution_rejected": _contribution_rejected,
    "contribution_scheduled": _contribution_scheduled,
}

#: Templates ``participant_mail`` composes: all participant mails.
PARTICIPANT_TEMPLATES = frozenset(_BUILDERS)


def participant_mail(template, context):
    """The mail for ``template``; raises ``KeyError`` for unknown templates."""
    return _BUILDERS[template](context)
