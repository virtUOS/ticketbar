# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Follow-up questions ("Nachfragen"): send an event question to registrants.

Do not import ``registrations.services`` at module level (circular import);
import it lazily instead.
"""
from django.db import transaction
from django.utils import timezone

from events.models import Event
from registrations.messages import eligible_registrations
from registrations.models import Inquiry, Message, TimelineEntry


def send_inquiry(event, question, *, author, audience, statuses=None, ids=None, now=None):
    """Create an inquiry and write its timeline entries.

    Returns ``(inquiry, skipped)``; ``skipped`` counts selected IDs that did
    not become recipients (foreign, ineligible or already answered). Only
    timeline entries are written; mail delivery happens separately.
    """
    from registrations.services import RegistrationError

    if question.event_id != event.pk:
        raise ValueError("question does not belong to event")
    now = now or timezone.now()
    with transaction.atomic():
        locked = Event.objects.select_for_update().get(pk=event.pk)
        if locked.starts_at is not None and now >= locked.starts_at:
            raise RegistrationError("event_started")
        recipients = eligible_registrations(locked).exclude(
            answers__has_key=str(question.pk)
        )
        if audience == Message.Audience.SELECTED:
            recipients = recipients.filter(pk__in=ids or [])
        else:
            recipients = recipients.filter(status__in=statuses or [])
        recipients = list(recipients)
        if not recipients:
            raise RegistrationError("no_recipients")
        inquiry = Inquiry.objects.create(
            event=locked,
            question=question,
            audience=audience,
            statuses=list(statuses or []) if audience == Message.Audience.STATUSES else [],
            author=author,
            recipient_count=len(recipients),
        )
        # The tick step `send_messages` sends the mails.
        TimelineEntry.objects.bulk_create(
            [
                TimelineEntry(
                    registration=r,
                    kind=TimelineEntry.Kind.INQUIRY,
                    actor=author,
                    data={"inquiry_id": inquiry.pk, "question_id": question.pk},
                )
                for r in recipients
            ]
        )
    skipped = (
        len(set(ids or [])) - len(recipients)
        if audience == Message.Audience.SELECTED
        else 0
    )
    return inquiry, skipped


def answered_count(question):
    """``(answered, base)``: base is the eligible registrations; for a hidden
    question only those that were asked by inquiry."""
    base = eligible_registrations(question.event)
    if not question.in_form:
        asked = TimelineEntry.objects.filter(
            kind=TimelineEntry.Kind.INQUIRY, data__question_id=question.pk
        ).values("registration_id")
        base = base.filter(pk__in=asked)
    return base.filter(answers__has_key=str(question.pk)).count(), base.count()


def asked_question_ids(registration):
    """IDs of the questions this registration was asked by inquiry."""
    return {
        qid
        for qid in TimelineEntry.objects.filter(
            registration=registration, kind=TimelineEntry.Kind.INQUIRY
        ).values_list("data__question_id", flat=True)
        if qid is not None
    }
