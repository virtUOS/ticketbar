# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Retention: personal data of an event is deleted a configurable number of
days after it ends (``Organizer.retention_days``); the counts survive as an
``EventStats`` snapshot.
"""
import logging
from datetime import timedelta

from django.db import models, transaction
from django.db.models import Count, DurationField, ExpressionWrapper, F, Q, Sum
from django.utils import timezone

from events.models import Event, EventStats, InviteCode, TeamInvitation
from mailing.models import SentMail
from registrations.models import Registration, TimelineEntry

logger = logging.getLogger(__name__)

_STATUS_FIELDS = ("confirmed", "pending", "waitlisted", "cancelled", "rejected")


def due_events(now):
    """Events whose retention period has passed and that are not purged yet."""
    deadline = ExpressionWrapper(
        F("ends_at")
        + ExpressionWrapper(
            F("organizer__retention_days") * timedelta(days=1),
            output_field=DurationField(),
        ),
        output_field=models.DateTimeField(),
    )
    return (
        Event.objects.filter(personal_data_deleted_at__isnull=True)
        .annotate(retention_deadline=deadline)
        .filter(retention_deadline__lte=now)
    )


def _snapshot(event, now):
    regs = Registration.objects.filter(event=event)
    agg = regs.aggregate(
        registrations_total=Count("pk"),
        companions_total=Sum("companions", default=0),
        verified_total=Count("pk", filter=Q(email_verified_at__isnull=False)),
        **{s: Count("pk", filter=Q(status=s)) for s in _STATUS_FIELDS},
    )
    agg["seats_total"] = agg["registrations_total"] + agg["companions_total"]
    agg["expired"] = (
        TimelineEntry.objects.filter(
            registration__event=event, kind=TimelineEntry.Kind.EXPIRED
        )
        .values("registration")
        .distinct()
        .count()
    )
    stats, _ = EventStats.objects.update_or_create(
        event=event, defaults={**agg, "created_at": now}
    )
    return stats


def _delete_mails(prefix, pks):
    """Delete ``<prefix>:<pk>`` and ``<prefix>:<pk>:<n>`` mails (exact pk match)."""
    for pk in pks:
        SentMail.objects.filter(
            Q(key=f"{prefix}:{pk}") | Q(key__startswith=f"{prefix}:{pk}:")
        ).delete()


def purge_event(event, *, now):
    """Write the snapshot, then delete the event's personal data. Idempotent:
    an already purged event keeps its first snapshot."""
    with transaction.atomic():
        event = Event.objects.select_for_update().get(pk=event.pk)
        if event.personal_data_deleted_at is not None:
            return EventStats.objects.get(event=event)
        stats = _snapshot(event, now)
        # Mails without a registration (code and team invitations) carry the
        # address, code and token; find them before their owners change.
        code_ids = list(
            InviteCode.objects.filter(quota__event=event).values_list("pk", flat=True)
        )
        invitation_ids = list(
            TeamInvitation.objects.filter(event=event).values_list("pk", flat=True)
        )
        _delete_mails("invite-code", code_ids)
        _delete_mails("team-invite", invitation_ids)
        # Cascades to timeline entries and sent mails.
        Registration.objects.filter(event=event).delete()
        TeamInvitation.objects.filter(event=event).delete()
        InviteCode.objects.filter(quota__event=event).exclude(email="").update(email="")
        Event.objects.filter(pk=event.pk).update(personal_data_deleted_at=now)
        return stats


def run(now=None):
    """Purge every due event, each in its own transaction; returns the count."""
    now = now or timezone.now()
    purged = 0
    for event in due_events(now):
        try:
            purge_event(event, now=now)
        except Exception:
            logger.exception("retention purge failed for event %s", event.pk)
            continue
        purged += 1
    return purged
