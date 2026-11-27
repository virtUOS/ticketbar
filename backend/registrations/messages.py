# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Messages to participants: who may see which message.

Do not import ``registrations.services`` at module level (it imports
``mailing.notify``, which imports this module); import it lazily instead.
"""
from django.db.models import Q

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
