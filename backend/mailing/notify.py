# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Participant mails triggered by timeline entries.

``registrations.services`` registers ``on_timeline_id`` via
``transaction.on_commit`` for every new TimelineEntry, so mails render the
committed state and nothing is sent for rolled-back transactions. Each entry
sends at most one mail (key ``tl:<entry id>``).
"""
import logging
from datetime import date, timedelta

from django.db.models import CharField, Exists, OuterRef, Value
from django.db.models.functions import Cast, Concat
from django.utils import formats, timezone, translation
from django.utils.translation import gettext as _
from django.utils.translation import pgettext

from events.models import Question
from events.schedule import event_day_bounds
from mailing.calendar_links import links_for
from mailing.compose import participant_mail
from mailing.ics import ICS_FILENAME, ICS_MIMETYPE, build_ics
from mailing.links import answer_url, attend_url, calendar_file_url, manage_url, verify_url
from mailing.models import SentMail
from mailing.render import render_both
from mailing.send import send_once
from registrations.engine.status import (
    ACTIVE,
    CANCELLED,
    CONFIRMED,
    PENDING,
    REJECTED,
    WAITLISTED,
)
from registrations.messages import visible_messages
from registrations.models import Message, TimelineEntry
from registrations.queries import waitlist_position

__all__ = [
    "catch_up",
    "manage_url",
    "on_timeline",
    "on_timeline_id",
    "send_messages",
    "status_label",
    "status_line",
]

logger = logging.getLogger(__name__)
Kind = TimelineEntry.Kind

VERIFY = "verify"
EVENT_CANCELLED = "event_cancelled"
EVENT_CHANGED = "event_changed"
MESSAGE = "message"
INQUIRY = "inquiry"
REMINDER = "reminder"
ATTENDANCE_REQUEST = "attendance_request"
ATTENDANCE_NUDGE = "attendance_nudge"
ATTENDANCE_RELEASED = "attendance_released"
CONTRIBUTION_SUBMITTED = "contribution_submitted"
CONTRIBUTION_ACCEPTED = "contribution_accepted"
CONTRIBUTION_REJECTED = "contribution_rejected"
CONTRIBUTION_SCHEDULED = "contribution_scheduled"
# Mail per contribution timeline kind.
CONTRIBUTION_TEMPLATES = {
    Kind.CONTRIBUTION_SUBMITTED: CONTRIBUTION_SUBMITTED,
    Kind.CONTRIBUTION_ACCEPTED: CONTRIBUTION_ACCEPTED,
    Kind.CONTRIBUTION_REJECTED: CONTRIBUTION_REJECTED,
    Kind.CONTRIBUTION_SCHEDULED: CONTRIBUTION_SCHEDULED,
}
# Templates that point to the team's notes (my_registration_section).
HINT_TEMPLATES = (CONFIRMED, PENDING, WAITLISTED)
# Templates that point to the "registered only" info pages.
PAGES_HINT_TEMPLATES = (CONFIRMED,)

# Mail for a registration's current status (after "registered"/"verified").
STATUS_TEMPLATES = {CONFIRMED: CONFIRMED, PENDING: PENDING, WAITLISTED: WAITLISTED}
# Mail for "status_changed" by its target status.
# A team cancellation (status_changed -> cancelled) uses the neutral
# "cancelled" mail, like a cancellation by the participant.
CHANGED_TEMPLATES = {
    CONFIRMED: CONFIRMED,
    PENDING: PENDING,
    REJECTED: REJECTED,
    CANCELLED: CANCELLED,
}
CALENDAR_TEMPLATES = (CONFIRMED, REMINDER, ATTENDANCE_REQUEST)
ATTENDANCE_TEMPLATES = (ATTENDANCE_REQUEST, ATTENDANCE_NUDGE, ATTENDANCE_RELEASED)
# Timeline kinds that never send a mail; catch_up() skips them.
SILENT_KINDS = (
    Kind.EXPIRED,
    Kind.NOTE,
    Kind.ATTENDANCE_CONFIRMED,
    Kind.ANSWERED,
)


def _with_ics(template, entry):
    """Attach a calendar entry to confirmations, and a cancellation of it
    only to participants who had received one (were confirmed)."""
    if template == EVENT_CANCELLED:
        return entry.data.get("from") == CONFIRMED
    if template == EVENT_CHANGED:
        return entry.registration.status == CONFIRMED
    return template == CONFIRMED  # no calendar file with reminder/attendance mails


def _subject(template, title):
    subjects = {
        VERIFY: _("Please confirm your registration: %(title)s"),
        CONFIRMED: _("Registration confirmed: %(title)s"),
        PENDING: _("Registration received: %(title)s"),
        WAITLISTED: _("Waiting list: %(title)s"),
        REJECTED: _("Registration declined: %(title)s"),
        CANCELLED: _("Registration cancelled: %(title)s"),
        EVENT_CANCELLED: _("Event cancelled: %(title)s"),
        EVENT_CHANGED: _("Change: %(title)s"),
        REMINDER: _("Reminder: %(title)s"),
        ATTENDANCE_REQUEST: _("Are you still coming? %(title)s"),
        ATTENDANCE_NUDGE: _("Please confirm your attendance: %(title)s"),
        ATTENDANCE_RELEASED: _("Place released: %(title)s"),
        INQUIRY: _("A question about %(title)s"),
        CONTRIBUTION_SUBMITTED: _("Contribution received: %(title)s"),
        CONTRIBUTION_ACCEPTED: _("Contribution accepted: %(title)s"),
        CONTRIBUTION_REJECTED: _("Contribution not accepted: %(title)s"),
        CONTRIBUTION_SCHEDULED: _("Contribution scheduled: %(title)s"),
    }
    return subjects[template] % {"title": title}


def _needs_verification(registration):
    return (
        registration.event.require_email_verification
        and registration.email_verified_at is None
    )


def status_label(status, *, unverified=False, position=None):
    """Status name of spec §6.3 in the active language.

    ``unverified``: active, but the required e-mail confirmation is missing;
    ``position``: place on the waiting list (for ``waitlisted``).
    """
    if status in ACTIVE and unverified:
        return pgettext("participant status", "Email not confirmed")
    if status == CONFIRMED:
        return pgettext("participant status", "Confirmed")
    if status == PENDING:
        return pgettext("participant status", "Provisional – under review by the team")
    if status == WAITLISTED:
        return pgettext("participant status", "Waiting list (position %(n)s)") % {
            "n": position
        }
    if status == REJECTED:
        return pgettext("participant status", "Declined")
    return pgettext("participant status", "Cancelled")


def _local_datetime(value):
    """Date and time of day: deadlines end at a time, not at midnight."""
    return formats.date_format(timezone.localtime(value), "DATETIME_FORMAT")


def _attendance_open(registration, now=None):
    """Confirmed, not yet confirmed attendance and the deadline still ahead."""
    due = registration.attendance_due_at
    return (
        registration.status == CONFIRMED
        and registration.attendance_confirmed_at is None
        and due is not None
        and due > (now or timezone.now())
    )


def status_line(registration):
    """Status name as shown to participants (spec §6.3), in the active language."""
    status = registration.status
    unverified = _needs_verification(registration)
    position = (
        waitlist_position(registration)
        if status == WAITLISTED and not unverified
        else None
    )
    line = status_label(status, unverified=unverified, position=position)
    if status == CONFIRMED and not unverified:
        if registration.attendance_confirmed_at is not None:
            line += _(" – attendance confirmed")
        elif registration.attendance_due_at is not None:
            line += _(" – please confirm your attendance by %(date)s") % {
                "date": _local_datetime(registration.attendance_due_at)
            }
    return line


def _status_template(entry):
    """Template for "registered"/"verified": the registration's current status.

    Skipped when a later status change exists for the registration: that entry
    sends its own mail (e.g. verify() promoting a waiter in the same
    transaction would otherwise produce two "confirmed" mails).
    """
    registration = entry.registration
    if registration.timeline.filter(
        pk__gt=entry.pk,
        kind__in=(
            Kind.STATUS_CHANGED,
            Kind.CANCELLED_BY_PARTICIPANT,
            Kind.EVENT_CANCELLED,
            Kind.EXPIRED,
            Kind.ATTENDANCE_RELEASED,
        ),
    ).exists():
        return None
    return STATUS_TEMPLATES.get(registration.status)


def choose_template(entry):
    """Template name for ``entry`` or None if it sends no mail."""
    registration = entry.registration
    if entry.kind == Kind.REGISTERED:
        if _needs_verification(registration):
            # A cancelled registration can no longer be verified (catch_up
            # may see the entry after the registration expired).
            return VERIFY if registration.status in ACTIVE else None
        return _status_template(entry)
    if entry.kind == Kind.VERIFIED:
        return _status_template(entry)
    if entry.kind == Kind.STATUS_CHANGED:
        return CHANGED_TEMPLATES.get(entry.data.get("to"))
    if entry.kind == Kind.CANCELLED_BY_PARTICIPANT:
        return CANCELLED
    if entry.kind == Kind.EVENT_CANCELLED:
        return EVENT_CANCELLED
    if entry.kind == Kind.EVENT_CHANGED:
        # Waitlisted/cancelled/rejected at send time: the change is moot.
        return EVENT_CHANGED if registration.status in (CONFIRMED, PENDING) else None
    if entry.kind == Kind.MESSAGE:
        # Cancelled/rejected at send time: the message no longer applies.
        return MESSAGE if registration.status in ACTIVE else None
    if entry.kind == Kind.INQUIRY:
        # Moot once answered, cancelled/rejected or the event has started.
        if registration.status not in ACTIVE:
            return None
        if timezone.now() >= registration.event.starts_at:
            return None
        question = _inquiry_question(entry)
        if question is None or str(question.pk) in registration.answers:
            return None
        return INQUIRY
    if entry.kind == Kind.REMINDER:
        # Too late once the event has started (e.g. sent by catch_up).
        started = timezone.now() >= registration.event.starts_at
        return REMINDER if registration.status == CONFIRMED and not started else None
    if entry.kind == Kind.ATTENDANCE_REQUESTED:
        return ATTENDANCE_REQUEST if _attendance_open(registration) else None
    if entry.kind == Kind.ATTENDANCE_NUDGED:
        return ATTENDANCE_NUDGE if _attendance_open(registration) else None
    if entry.kind == Kind.ATTENDANCE_RELEASED:
        return ATTENDANCE_RELEASED
    if entry.kind in CONTRIBUTION_TEMPLATES:
        # Cancelled/rejected at send time: no mails about contributions.
        return (
            CONTRIBUTION_TEMPLATES[entry.kind] if registration.status in ACTIVE else None
        )
    return None  # expired, note, attendance confirmed


def _scheduled_when(data):
    """"6. Oktober 2027, 09:30–10:15" in the active language."""
    day = date.fromisoformat(str(data["date"]))
    return (
        f"{formats.date_format(day, 'DATE_FORMAT')}, "
        f"{data['start']}\u2013{data['end']}"
    )


def _change_labels(entry):
    labels = {"time": _("time"), "place": _("place")}
    return [labels[c] for c in entry.data.get("changes", []) if c in labels]


def mail_days(event):
    """The event's days for mail texts (local times)."""
    days = []
    for start, end in event_day_bounds(event):
        start, end = timezone.localtime(start), timezone.localtime(end)
        days.append(
            {
                "starts_at": start,
                "ends_at": end,
                "same_day": start.date() == end.date(),
            }
        )
    return days


def _inquiry_question(entry):
    """The event question an inquiry entry asks, or None if it is gone."""
    return Question.objects.filter(
        pk=entry.data.get("question_id"), event_id=entry.registration.event_id
    ).first()


def _inquiry_links(registration, question):
    """(label, url) pairs of the answer links; call inside the language override."""
    qid = question.pk
    if question.kind == Question.Kind.CHOICE:
        links = [
            (label, answer_url(registration, qid, i))
            for i, label in enumerate(question.option_labels(registration.language))
        ]
    elif question.kind == Question.Kind.BOOL:
        links = [
            (pgettext("inquiry answer", "Yes"), answer_url(registration, qid, 1)),
            (pgettext("inquiry answer", "No"), answer_url(registration, qid, 0)),
        ]
    else:
        return [(pgettext("inquiry answer", "Answer"), answer_url(registration, qid))]
    if question.kind == Question.Kind.CHOICE and question.allow_other:
        links.append(
            (pgettext("inquiry answer", "Other"), answer_url(registration, qid))
        )
    return links


def _message_texts(entry, language):
    """(subject, body) of a message entry, or None if the message is gone."""
    message = Message.objects.filter(pk=entry.data.get("message_id")).first()
    return message.text(language) if message else None


def on_timeline(entry):
    """Send the mail for ``entry`` (at most once per entry)."""
    template = choose_template(entry)
    if template is None:
        return None
    registration = entry.registration
    event = registration.event
    contact = event.effective_contact_email()
    message_texts = None
    if template == MESSAGE:
        message_texts = _message_texts(entry, registration.language)
        if message_texts is None:
            return None
    with translation.override(registration.language):
        context = {
            "name": registration.name,
            "status_line": status_line(registration),
            "title": event.title,
            "starts_at": timezone.localtime(event.starts_at),
            "ends_at": timezone.localtime(event.ends_at),
            "same_day": timezone.localdate(event.starts_at)
            == timezone.localdate(event.ends_at),
            "days": mail_days(event),
            "location": event.location_line(),
            "manage_url": manage_url(registration),
            "verify_url": verify_url(registration),
            "contact_email": contact,
            "changes": _change_labels(entry),
            "status": registration.status,
            "unverified": _needs_verification(registration),
            "with_ics": _with_ics(template, entry),
        }
        if template in CALENDAR_TEMPLATES:
            context["calendar_links"] = links_for(registration)
            context["calendar_file_url"] = calendar_file_url(registration)
        if template in ATTENDANCE_TEMPLATES or template == CONFIRMED:
            due = registration.attendance_due_at
            context["due_at"] = timezone.localtime(due) if due else None
            context["attend_open"] = _attendance_open(registration)
            context["attend_yes_url"] = attend_url(registration, True)
            context["attend_no_url"] = attend_url(registration, False)
        if template == REMINDER:
            # The actual distance at sending time, not the configured day
            # (the background run may have been late); 0 means today.
            context["reminder_days"] = (
                timezone.localdate(event.starts_at) - timezone.localdate()
            ).days
        if template == INQUIRY:
            question = _inquiry_question(entry)
            context["question_label"] = question.label
            context["question_hint"] = question.hint
            context["answer_links"] = _inquiry_links(registration, question)
        if template in HINT_TEMPLATES:
            context["has_messages"] = visible_messages(registration).exists()
        if template in PAGES_HINT_TEMPLATES:
            # Imported here: program.public imports registrations.api.
            from program.public import participant_pages

            context["has_participant_pages"] = bool(participant_pages(registration))
        if template in CONTRIBUTION_TEMPLATES.values():
            context["contribution_title"] = str(entry.data.get("title", ""))
            context["contribution_note"] = str(entry.data.get("note", "") or "")
        if template == CONTRIBUTION_SCHEDULED:
            context["contribution_when"] = _scheduled_when(entry.data)
            context["contribution_room"] = (
                _("for all participants")
                if entry.data.get("plenary")
                else str(entry.data.get("room", "") or "")
            )
        if message_texts is not None:
            context["message_body"] = message_texts[1]
        body, html = render_both(participant_mail(template, context))
        if message_texts is not None:
            subject = f"{event.title}: {message_texts[0]}"
            limit = SentMail._meta.get_field("subject").max_length
            if len(subject) > limit:
                subject = subject[: limit - 1] + "…"
        else:
            subject = _subject(template, event.title)
        attachments = []
        if context["with_ics"]:
            attachments.append(
                {
                    "filename": ICS_FILENAME,
                    "content": build_ics(
                        registration, cancelled=template == EVENT_CANCELLED
                    ),
                    "mimetype": ICS_MIMETYPE,
                }
            )
    return send_once(
        f"tl:{entry.id}",
        to=registration.email,
        subject=subject,
        body=body,
        html=html,
        reply_to=contact,
        attachments=attachments,
        registration=registration,
    )


def on_timeline_id(entry_id):
    """on_commit callback: reload the committed entry and mail it.

    Returns the SentMail row, or None if nothing was sent. Never raises, so a rendering problem cannot surface as an error of the
    already committed registration request.
    """
    try:
        entry = (
            TimelineEntry.objects.select_related(
                "registration__event__organizer", "registration__event__venue"
            )
            .filter(pk=entry_id)
            .first()
        )
        if entry is not None:
            return on_timeline(entry)
    except Exception:  # noqa: BLE001
        logger.exception("mail for timeline entry %s failed", entry_id)
    return None


def catch_up(days=3):
    """Send mails of recent timeline entries that have no SentMail yet.

    Covers mails lost between commit and ``send_once`` (process crash, render
    or database error in ``on_timeline_id``); delivery failures after the row
    exists are ``retry_pending``'s job. Entries whose mapping sends nothing
    (e.g. a "registered" entry superseded by a status change) are re-checked
    on each run within the window; that check is a cheap query. Returns the
    number of mails sent now.
    """
    since = timezone.now() - timedelta(days=days)
    mailed = SentMail.objects.filter(
        key=Concat(Value("tl:"), Cast(OuterRef("pk"), CharField()))
    )
    entry_ids = list(
        TimelineEntry.objects.filter(created_at__gte=since)
        .exclude(kind__in=SILENT_KINDS + (Kind.MESSAGE, Kind.INQUIRY))
        .exclude(Exists(mailed))
        .order_by("created_at", "id")
        .values_list("pk", flat=True)
    )
    return _send_entries(entry_ids)


def _send_entries(entry_ids):
    sent = 0
    for entry_id in entry_ids:
        row = on_timeline_id(entry_id)
        if row is not None and row.sent_at is not None:
            sent += 1
    return sent


def send_messages(days=30, limit=500):
    """Mail the participants' message and inquiry entries that have no SentMail yet.

    Messages and inquiries are only written as timeline entries (see
    ``registrations.messages.send_message`` and ``registrations.inquiries``); this background step delivers
    them, oldest first, at most ``limit`` per run. Entries that send nothing
    (registration no longer active, message deleted) are only skipped.
    Returns the number of mails sent now.
    """
    since = timezone.now() - timedelta(days=days)
    mailed = SentMail.objects.filter(
        key=Concat(Value("tl:"), Cast(OuterRef("pk"), CharField()))
    )
    entry_ids = list(
        TimelineEntry.objects.filter(
            kind__in=(Kind.MESSAGE, Kind.INQUIRY),
            created_at__gte=since,
            # Only the active-status filter is mirrored from choose_template
            # (inactive registrations never get a SentMail and must not occupy
            # the limited slots); the remaining checks happen in choose_template.
            registration__status__in=ACTIVE,
        )
        .exclude(Exists(mailed))
        .order_by("created_at", "id")
        .values_list("pk", flat=True)[:limit]
    )
    return _send_entries(entry_ids)
