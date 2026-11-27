# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Messages to participants: who may see which message.

Do not import ``registrations.services`` at module level (it imports
``mailing.notify``, which imports this module); import it lazily instead.
"""
from django.db import transaction
from django.db.models import Q

from events.models import Event
from mailing.models import SentMail
from registrations.engine import status as st
from registrations.models import Message, Registration, TimelineEntry

MESSAGE_STATUSES = (st.CONFIRMED, st.PENDING, st.WAITLISTED)


def eligible_registrations(event):
    """Registrations that may receive messages of ``event``."""
    qs = Registration.objects.filter(event=event, status__in=MESSAGE_STATUSES)
    if event.require_email_verification:
        qs = qs.filter(email_verified_at__isnull=False)
    return qs


def visible_messages(registration):
    """Messages the participant may read on the status page, newest first.

    Delivered messages (timeline entry) stay visible; status messages that
    were sent before the registration also show for matching, eligible ones.
    """
    delivered = TimelineEntry.objects.filter(
        registration=registration, kind=TimelineEntry.Kind.MESSAGE
    ).values_list("data__message_id", flat=True)
    cond = Q(pk__in=list(delivered))
    if eligible_registrations(registration.event).filter(pk=registration.pk).exists():
        cond |= Q(
            audience=Message.Audience.STATUSES,
            statuses__contains=[registration.status],
        )
    return Message.objects.filter(event=registration.event_id).filter(cond).distinct()


def send_message(event, *, author, texts, audience, statuses=None, ids=None):
    """Create a message and deliver it to the matching registrations.

    Returns ``(message, skipped)``; ``skipped`` counts selected IDs that are
    not eligible recipients. Raises ``RegistrationError("no_recipients")`` if
    nobody is left (nothing is saved). Only timeline entries are written; mail
    delivery happens separately.
    """
    from registrations.services import RegistrationError

    with transaction.atomic():
        locked = Event.objects.select_for_update().get(pk=event.pk)
        recipients = eligible_registrations(locked)
        if audience == Message.Audience.SELECTED:
            recipients = recipients.filter(pk__in=ids or [])
        else:
            recipients = recipients.filter(status__in=statuses or [])
        recipients = list(recipients)
        if not recipients:
            raise RegistrationError("no_recipients")
        message = Message.objects.create(
            event=locked,
            audience=audience,
            statuses=list(statuses or []) if audience == Message.Audience.STATUSES else [],
            author=author,
            recipient_count=len(recipients),
            **texts,
        )
        TimelineEntry.objects.bulk_create(
            [
                TimelineEntry(
                    registration=r,
                    kind=TimelineEntry.Kind.MESSAGE,
                    actor=author,
                    data={"message_id": message.pk},
                )
                for r in recipients
            ]
        )
    skipped = (
        len(set(ids or [])) - len(recipients)
        if audience == Message.Audience.SELECTED
        else 0
    )
    return message, skipped


def message_stats(message_ids):
    """``{message_id: (sent_count, open_count)}`` in a constant number of queries.

    ``sent_count``: mails actually sent. ``open_count``: entries without a sent
    mail whose registration is still active (they will still be mailed).
    """
    message_ids = list(message_ids)
    stats = {mid: [0, 0] for mid in message_ids}
    if not message_ids:
        return {}
    rows = list(
        TimelineEntry.objects.filter(
            kind=TimelineEntry.Kind.MESSAGE, data__message_id__in=message_ids
        ).values_list("pk", "data__message_id", "registration__status")
    )
    sent = set(
        SentMail.objects.filter(
            key__in=[f"tl:{pk}" for pk, _, _ in rows], sent_at__isnull=False
        ).values_list("key", flat=True)
    )
    for pk, mid, reg_status in rows:
        if mid not in stats:
            continue
        if f"tl:{pk}" in sent:
            stats[mid][0] += 1
        elif reg_status in st.ACTIVE:
            stats[mid][1] += 1
    return {mid: (s, o) for mid, (s, o) in stats.items()}


def sent_count(message):
    """How many of the message's mails have actually been sent."""
    return message_stats([message.pk]).get(message.pk, (0, 0))[0]
