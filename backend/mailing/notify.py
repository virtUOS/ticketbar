# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Participant mails triggered by timeline entries.

``registrations.services`` registers ``on_timeline_id`` via
``transaction.on_commit`` for every new TimelineEntry, so mails render the
committed state and nothing is sent for rolled-back transactions. Each entry
sends at most one mail (key ``tl:<entry id>``).
"""
import logging
import re

from django.template.loader import render_to_string
from django.utils import timezone, translation
from django.utils.translation import gettext as _
from django.utils.translation import pgettext

from mailing.ics import ICS_FILENAME, ICS_MIMETYPE, build_ics
from mailing.links import manage_url, verify_url
from mailing.send import send_once
from registrations.engine.status import (
    ACTIVE,
    CANCELLED,
    CONFIRMED,
    PENDING,
    REJECTED,
    WAITLISTED,
)
from registrations.models import Registration, TimelineEntry

__all__ = ["manage_url", "on_timeline", "on_timeline_id", "status_line"]

logger = logging.getLogger(__name__)
Kind = TimelineEntry.Kind

VERIFY = "verify"
EVENT_CANCELLED = "event_cancelled"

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
WITH_ICS = {CONFIRMED, EVENT_CANCELLED}


def _subject(template, title):
    subjects = {
        VERIFY: _("Please confirm your registration: %(title)s"),
        CONFIRMED: _("Registration confirmed: %(title)s"),
        PENDING: _("Registration received: %(title)s"),
        WAITLISTED: _("Waiting list: %(title)s"),
        REJECTED: _("Registration declined: %(title)s"),
        CANCELLED: _("Registration cancelled: %(title)s"),
        EVENT_CANCELLED: _("Event cancelled: %(title)s"),
    }
    return subjects[template] % {"title": title}


def _tidy(text):
    """Collapse the blank lines template tags leave behind."""
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def _needs_verification(registration):
    return (
        registration.event.require_email_verification
        and registration.email_verified_at is None
    )


def waitlist_position(registration):
    """1-based place among eligible waiters of the same quota."""
    waiters = Registration.objects.filter(
        quota_id=registration.quota_id, status=WAITLISTED
    )
    if registration.event.require_email_verification:
        waiters = waiters.filter(email_verified_at__isnull=False)
    ahead = [
        (created_at, pk)
        for created_at, pk in waiters.values_list("created_at", "id")
        if (created_at, pk) < (registration.created_at, registration.pk)
    ]
    return len(ahead) + 1


def status_line(registration):
    """Status name as shown to participants (spec §6.3), in the active language."""
    status = registration.status
    if status in ACTIVE and _needs_verification(registration):
        return pgettext("participant status", "Email not confirmed")
    if status == CONFIRMED:
        return pgettext("participant status", "Confirmed")
    if status == PENDING:
        return pgettext("participant status", "Provisional – under review by the team")
    if status == WAITLISTED:
        return pgettext("participant status", "Waiting list (position %(n)s)") % {
            "n": waitlist_position(registration)
        }
    if status == REJECTED:
        return pgettext("participant status", "Declined")
    return pgettext("participant status", "Cancelled")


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
        ),
    ).exists():
        return None
    return STATUS_TEMPLATES.get(registration.status)


def choose_template(entry):
    """Template name for ``entry`` or None if it sends no mail."""
    registration = entry.registration
    if entry.kind == Kind.REGISTERED:
        if _needs_verification(registration):
            return VERIFY
        return _status_template(entry)
    if entry.kind == Kind.VERIFIED:
        return _status_template(entry)
    if entry.kind == Kind.STATUS_CHANGED:
        return CHANGED_TEMPLATES.get(entry.data.get("to"))
    if entry.kind == Kind.CANCELLED_BY_PARTICIPANT:
        return CANCELLED
    if entry.kind == Kind.EVENT_CANCELLED:
        return EVENT_CANCELLED
    return None  # expired, note


def on_timeline(entry):
    """Send the mail for ``entry`` (at most once per entry)."""
    template = choose_template(entry)
    if template is None:
        return None
    registration = entry.registration
    event = registration.event
    contact = event.effective_contact_email()
    with translation.override(registration.language):
        context = {
            "name": registration.name,
            "status_line": status_line(registration),
            "title": event.title,
            "starts_at": timezone.localtime(event.starts_at),
            "ends_at": timezone.localtime(event.ends_at),
            "same_day": timezone.localdate(event.starts_at)
            == timezone.localdate(event.ends_at),
            "location": event.location_line(),
            "manage_url": manage_url(registration),
            "verify_url": verify_url(registration),
            "contact_email": contact,
        }
        body = _tidy(render_to_string(f"mailing/{template}.txt", context))
        subject = _subject(template, event.title)
        attachments = []
        if template in WITH_ICS:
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
        reply_to=contact,
        attachments=attachments,
    )


def on_timeline_id(entry_id):
    """on_commit callback: reload the committed entry and mail it.

    Never raises, so a rendering problem cannot surface as an error of the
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
            on_timeline(entry)
    except Exception:  # noqa: BLE001
        logger.exception("mail for timeline entry %s failed", entry_id)
